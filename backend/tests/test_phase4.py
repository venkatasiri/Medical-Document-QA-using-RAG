"""
Phase 4 tests: Embedding, Vector Store, Gemini LLM, Chat pipeline, Health checks.

These tests do NOT require a live ChromaDB or Gemini API.
Slow tests (marked @pytest.mark.slow) require an actual model download and are
excluded from the default CI run.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock


# ─────────────────────────────────────────────────────────────────────────────
# Embedding provider tests
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.slow
def test_embedding_provider_loads():
    st = pytest.importorskip("sentence_transformers")
    from app.services.embedding.sentence_transformer_provider import SentenceTransformerProvider
    provider = SentenceTransformerProvider("all-MiniLM-L6-v2")
    embedding = provider.embed_text("What is diabetes?")
    assert isinstance(embedding, list)
    assert len(embedding) == 384
    assert all(isinstance(v, float) for v in embedding)


def test_embedding_dimension():
    pytest.importorskip("sentence_transformers")
    from app.services.embedding.sentence_transformer_provider import SentenceTransformerProvider
    provider = SentenceTransformerProvider("all-MiniLM-L6-v2")
    assert provider.dimension() == 384


@pytest.mark.slow
def test_embedding_consistency():
    pytest.importorskip("sentence_transformers")
    from app.services.embedding.sentence_transformer_provider import SentenceTransformerProvider
    provider = SentenceTransformerProvider("all-MiniLM-L6-v2")
    text = "Insulin resistance is a key factor in type 2 diabetes."
    e1 = provider.embed_text(text)
    e2 = provider.embed_text(text)
    assert e1 == e2


# ─────────────────────────────────────────────────────────────────────────────
# Gemini LLM provider tests
# ─────────────────────────────────────────────────────────────────────────────

def test_gemini_provider_ready_with_key():
    from app.services.llm.gemini_provider import GeminiProvider
    p = GeminiProvider(api_key="test-key-abc", model="gemini-2.0-flash", temperature=0.1, max_tokens=1500)
    assert p.is_ready() is True


def test_gemini_provider_not_ready_without_key():
    from app.services.llm.gemini_provider import GeminiProvider
    p = GeminiProvider(api_key="", model="gemini-2.0-flash", temperature=0.1, max_tokens=1500)
    assert p.is_ready() is False


def test_gemini_provider_name():
    from app.services.llm.gemini_provider import GeminiProvider
    p = GeminiProvider(api_key="test-key", model="gemini-2.0-flash", temperature=0.1, max_tokens=1500)
    assert p.provider_name == "gemini"


# ─────────────────────────────────────────────────────────────────────────────
# Vector store base / SearchResult tests
# ─────────────────────────────────────────────────────────────────────────────

def test_search_result_structure():
    from app.services.vector_store.base import SearchResult
    r = SearchResult(
        chunk_id="chunk-123",
        document_id="doc-456",
        score=0.92,
        text="Insulin regulates blood glucose levels.",
        metadata={"filename": "diabetes.pdf", "page_number": 3, "section": "Treatment"},
    )
    assert r.chunk_id == "chunk-123"
    assert r.document_id == "doc-456"
    assert r.score == 0.92
    assert r.metadata["filename"] == "diabetes.pdf"


# ─────────────────────────────────────────────────────────────────────────────
# Health check endpoint tests
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_embedding_check(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    services = response.json()["data"]["services"]
    assert "embedding" in services
    assert "status" in services["embedding"]


@pytest.mark.asyncio
async def test_health_no_longer_pending(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    services = response.json()["data"]["services"]
    assert services.get("llm", {}).get("status") != "pending_phase4"
    assert "embedding" in services


# ─────────────────────────────────────────────────────────────────────────────
# Chat abstention test
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_chat_abstains_when_no_relevant_chunks(client):
    """
    When both vector and keyword retrieval return empty lists, the chat
    endpoint must abstain rather than call Gemini or hallucinate an answer.

    get_settings is patched so that gemini_api_key is non-empty, allowing
    the request to pass the LLM-configured guard and reach the retrieval step.
    """
    from app.core.config import Settings

    # Build a minimal settings object that looks configured
    mock_settings = Settings.model_construct(
        gemini_api_key="test-key-for-abstention",
        llm_provider="gemini",
        llm_model="gemini-2.0-flash",
        top_k_dense=10,
        top_k_final=5,
        min_retrieval_score=0.3,
        min_evidence_chunks=1,
    )

    with patch("app.api.chat.get_settings", return_value=mock_settings), \
         patch("app.api.chat._retrieve_chunks_vector", new_callable=AsyncMock, return_value=[]), \
         patch("app.api.chat._retrieve_chunks_keyword", new_callable=AsyncMock, return_value=[]):
        response = await client.post(
            "/api/chat/query",
            json={"question": "xyzzy_impossible_question_no_match"},
        )

    assert response.status_code == 200
    chat_data = response.json()["data"]
    abstained = chat_data.get("abstained", False)
    answer = chat_data.get("answer", "")
    assert abstained is True or "couldn't find" in answer.lower() or "no processed" in answer.lower()
