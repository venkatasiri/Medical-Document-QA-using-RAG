"""
MedRAG FastAPI application factory.
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import chat, conversations, documents, health
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.base import Base
from app.db.session import engine

# Import all models so Alembic / SQLAlchemy can discover them
import app.db.models  # noqa: F401

configure_logging()
logger = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown logic."""
    logger.info(
        "medrag.startup",
        version=settings.app_version,
        environment=settings.app_env,
        llm_provider=settings.llm_provider,
        embedding_provider=settings.embedding_provider,
        vector_store=settings.vector_store,
    )

    # Ensure upload directory exists
    os.makedirs(settings.upload_dir, exist_ok=True)

    # In development, create tables directly (production uses Alembic migrations)
    if settings.app_env in ("development", "test"):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("medrag.database.tables_created")
        except Exception as exc:
            logger.warning(
                "medrag.database.unavailable",
                error=str(exc),
                hint="Start PostgreSQL or use Docker Compose. The API will be partially unavailable.",
            )

    # ── LLM startup log ─────────────────────────────────────────────────────
    if settings.llm_provider == "groq":
        logger.info(
            "llm.groq_configured",
            model=settings.groq_model,
            ready=bool(settings.groq_api_key),
        )
    elif settings.llm_provider == "huggingface_local":
        import os as _os
        _config_path = _os.path.join(settings.local_llm_path, "config.json")
        if _os.path.isfile(_config_path):
            try:
                from app.services.llm.factory import get_llm_provider
                _llm = get_llm_provider()
                _llm._load_model()
                logger.info(
                    "[MODEL] Local LLM pre-loaded at startup",
                    model=settings.local_llm_model,
                )
            except Exception as _exc:
                logger.warning(
                    "[MODEL] Local LLM pre-load failed — will load on first request",
                    error=str(_exc)[:200],
                )
        else:
            logger.warning(
                "[MODEL] Local LLM not downloaded — run: python scripts/download_models.py",
                model=settings.local_llm_model,
                path=settings.local_llm_path,
            )

    yield

    logger.info("medrag.shutdown")
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="MedRAG API",
        description="Medical Document Question-Answering System using RAG",
        version=settings.app_version,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Global exception handler ──────────────────────────
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        # If the detail is already our envelope dict, return it directly
        if isinstance(exc.detail, dict) and "success" in exc.detail:
            return JSONResponse(status_code=exc.status_code, content=exc.detail)
        # Otherwise wrap it
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "data": None,
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": str(exc.detail),
                },
            },
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(
            "unhandled_exception",
            path=str(request.url),
            method=request.method,
            error=str(exc),
            exc_info=True,
        )
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "data": None,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected error occurred.",
                },
            },
        )

    # ── Routers ───────────────────────────────────────────
    app.include_router(health.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")
    app.include_router(conversations.router, prefix="/api")

    return app


app = create_app()
