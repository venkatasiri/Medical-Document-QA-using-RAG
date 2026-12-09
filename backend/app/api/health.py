"""
Health check endpoint.
Returns status of all dependent services: database, vector store, embedding, LLM.
"""

import asyncio

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import engine
from app.schemas.common import APIResponse

router = APIRouter()
logger = get_logger(__name__)


@router.get("/health", response_model=APIResponse[dict])
async def health_check():
    """
    Check the health of the application and its dependencies.
    Uses the engine directly (not get_db) to avoid session lifecycle issues.
    """
    settings = get_settings()
    checks: dict = {}

    # ── Database ─────────────────────────────────────────
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = {"status": "ok"}
    except Exception as exc:
        logger.error("health_check.database_failed", error=str(exc))
        checks["database"] = {"status": "error", "detail": "Database unreachable"}

    # ── Embedding ─────────────────────────────────────────
    try:
        _settings = get_settings()
        _provider = _settings.embedding_provider.lower()
        if _provider == "huggingface_medcpt":
            checks["embedding"] = {
                "status": "ok",
                "provider": "huggingface_medcpt",
                "article_model": _settings.medcpt_article_model,
                "query_model": _settings.medcpt_query_model,
                "article_path": _settings.medcpt_article_path,
                "query_path": _settings.medcpt_query_path,
                "detail": "MedCPT dual-encoder configured (models load lazily on first request)",
            }
        else:
            # sentence_transformers or any other provider — keep original try/except
            try:
                import sentence_transformers as _st
                checks["embedding"] = {
                    "status": "ok",
                    "provider": _settings.embedding_provider,
                    "model": _settings.embedding_model,
                    "detail": (
                        f"{_settings.embedding_model} "
                        f"(local, sentence-transformers v{_st.__version__})"
                    ),
                }
            except ImportError:
                checks["embedding"] = {
                    "status": "unavailable",
                    "detail": "sentence-transformers not installed",
                }
    except Exception as exc:
        checks["embedding"] = {"status": "error", "detail": str(exc)[:200]}

    # ── Vector store ─────────────────────────────────────
    try:
        import chromadb as _chromadb
        _vs = get_settings()

        def _chroma_ping():
            c = _chromadb.HttpClient(host=_vs.chroma_host, port=_vs.chroma_port)
            c.heartbeat()
            col = c.get_or_create_collection(_vs.chroma_collection)
            return col.count()

        _chunk_count = await asyncio.to_thread(_chroma_ping)
        if _chunk_count > 0:
            checks["vector_store"] = {
                "status": "ok",
                "provider": "chromadb",
                "detail": f"ChromaDB connected, {_chunk_count} chunks indexed",
            }
        else:
            checks["vector_store"] = {
                "status": "empty",
                "provider": "chromadb",
                "detail": "ChromaDB connected, collection empty",
            }
    except ImportError:
        checks["vector_store"] = {
            "status": "unavailable",
            "detail": "chromadb not installed",
        }
    except Exception:
        checks["vector_store"] = {
            "status": "unavailable",
            "provider": settings.vector_store,
            "detail": (
                f"ChromaDB unavailable at {settings.chroma_host}:{settings.chroma_port}"
            ),
        }

    # ── LLM ──────────────────────────────────────────────
    provider_name = settings.llm_provider
    if provider_name == "groq":
        groq_ready = bool(settings.groq_api_key)
        checks["llm"] = {
            "status": "ok" if groq_ready else "not_configured",
            "provider": "groq",
            "model": settings.groq_model,
            "detail": (
                f"Groq {settings.groq_model} ready (fast cloud inference)"
                if groq_ready
                else "GROQ_API_KEY not set in backend/.env"
            ),
        }
    elif provider_name == "huggingface_local":
        import os as _os
        model_path = settings.local_llm_path
        config_exists = _os.path.isfile(_os.path.join(model_path, "config.json"))
        try:
            from app.services.llm.factory import get_llm_provider
            llm = get_llm_provider()
            in_memory = llm.is_ready()
        except Exception:
            in_memory = False
        checks["llm"] = {
            "status": "ok" if config_exists else "not_downloaded",
            "provider": "huggingface_local",
            "model": settings.local_llm_model,
            "in_memory": in_memory,
            "detail": (
                f"{settings.local_llm_model} loaded in memory"
                if in_memory
                else f"{settings.local_llm_model} downloaded, not yet loaded"
                if config_exists
                else "Model not downloaded. Run: python scripts/download_models.py"
            ),
        }
    elif provider_name == "gemini":
        checks["llm"] = {
            "status": "external_api",
            "provider": "gemini",
            "detail": "Gemini API configured (external — may cause timeouts)",
        }
    else:
        checks["llm"] = {"status": "unconfigured", "provider": provider_name}

    overall = (
        "ok"
        if all(v.get("status") in ("ok", "empty") for v in checks.values())
        else "degraded"
    )

    return APIResponse.ok(
        {
            "status": overall,
            "version": settings.app_version,
            "environment": settings.app_env,
            "services": checks,
        }
    )
