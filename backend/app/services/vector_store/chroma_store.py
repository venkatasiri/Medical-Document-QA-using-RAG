"""
ChromaDB vector store backend.

Uses chromadb.HttpClient to connect to a running Chroma server.
Because chromadb's client is fully synchronous, every call is dispatched
with asyncio.to_thread() so the FastAPI event loop is never blocked.
"""

import asyncio
from typing import Optional

from app.core.logging import get_logger
from app.services.vector_store.base import SearchResult, VectorStore

logger = get_logger(__name__)


class ChromaStore(VectorStore):
    """Vector store backed by a remote ChromaDB HTTP server."""

    def __init__(self, host: str, port: int, collection_name: str) -> None:
        self._host = host
        self._port = port
        self._collection_name = collection_name
        self._client = None
        self._collection = None

    # ──────────────────────────────────────────────────────────────
    # Internal sync helpers (called inside asyncio.to_thread)
    # ──────────────────────────────────────────────────────────────

    def _get_collection(self):
        """
        Lazily initialise the HttpClient and fetch-or-create the collection.
        Safe to call multiple times — returns the cached collection after the
        first successful connection.
        """
        if self._collection is not None:
            return self._collection

        import chromadb

        logger.info(
            "chroma.connect",
            host=self._host,
            port=self._port,
            collection=self._collection_name,
        )
        self._client = chromadb.HttpClient(host=self._host, port=self._port)
        self._collection = self._client.get_or_create_collection(
            name=self._collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        return self._collection

    def _sync_add_chunks(self, chunks_data: list[dict]) -> int:
        col = self._get_collection()
        ids = [c["id"] for c in chunks_data]
        documents = [c["text"] for c in chunks_data]
        embeddings = [c["embedding"] for c in chunks_data]
        metadatas = [c.get("metadata", {}) for c in chunks_data]

        col.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        return len(ids)

    def _sync_search(
        self,
        query_embedding: list[float],
        top_k: int,
        filter_doc_ids: Optional[list[str]],
    ) -> list[SearchResult]:
        try:
            col = self._get_collection()

            where = None
            if filter_doc_ids is not None and len(filter_doc_ids) > 0:
                where = {"document_id": {"$in": filter_doc_ids}}

            # n_results must not exceed the number of items in the collection
            n_results = min(top_k, max(col.count(), 1))

            results = col.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where,
                include=["documents", "metadatas", "distances"],
            )

            search_results: list[SearchResult] = []
            ids = results.get("ids", [[]])[0]
            distances = results.get("distances", [[]])[0]
            documents = results.get("documents", [[]])[0]
            metadatas = results.get("metadatas", [[]])[0]

            for chunk_id, distance, text, meta in zip(
                ids, distances, documents, metadatas
            ):
                # Chroma cosine distance: 0 = identical, 2 = opposite
                # Convert to a [0, 1] similarity score
                score = max(0.0, min(1.0, 1.0 - distance))
                doc_id = meta.get("document_id", "") if meta else ""
                search_results.append(
                    SearchResult(
                        chunk_id=chunk_id,
                        document_id=doc_id,
                        score=score,
                        text=text or "",
                        metadata=meta or {},
                    )
                )

            return search_results

        except Exception as exc:  # noqa: BLE001
            logger.warning("chroma.search_failed", error=str(exc))
            return []

    def _sync_delete(self, document_id: str) -> int:
        col = self._get_collection()
        col.delete(where={"document_id": document_id})
        # ChromaDB delete() does not return a reliable count
        return 0

    def _sync_count(self) -> int:
        try:
            col = self._get_collection()
            return col.count()
        except Exception as exc:  # noqa: BLE001
            logger.warning("chroma.count_failed", error=str(exc))
            return 0

    def _sync_is_ready(self) -> bool:
        try:
            col = self._get_collection()  # noqa: F841 — exercises the connection
            self._client.heartbeat()
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("chroma.health_failed", error=str(exc))
            return False

    # ──────────────────────────────────────────────────────────────
    # Public async interface (VectorStore ABC)
    # ──────────────────────────────────────────────────────────────

    async def add_chunks(self, chunks_data: list[dict]) -> int:
        """Upsert chunks into ChromaDB. Returns number of chunks upserted."""
        return await asyncio.to_thread(self._sync_add_chunks, chunks_data)

    async def search(
        self,
        query_embedding: list[float],
        top_k: int,
        filter_doc_ids: Optional[list[str]] = None,
    ) -> list[SearchResult]:
        """Similarity search; returns up to top_k SearchResult objects."""
        return await asyncio.to_thread(
            self._sync_search, query_embedding, top_k, filter_doc_ids
        )

    async def delete_document(self, document_id: str) -> int:
        """Delete all vectors for document_id. Returns 0 (Chroma count not reliable)."""
        return await asyncio.to_thread(self._sync_delete, document_id)

    async def count(self) -> int:
        """Return total vector count in the collection."""
        return await asyncio.to_thread(self._sync_count)

    async def is_ready(self) -> bool:
        """Return True if the ChromaDB server is reachable."""
        return await asyncio.to_thread(self._sync_is_ready)
