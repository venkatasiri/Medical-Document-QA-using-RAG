"""
Application configuration loaded from environment variables.
All settings are validated at startup via pydantic-settings.
"""

from functools import lru_cache
from typing import List, Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────
    app_name: str = "MedRAG"
    app_version: str = "0.1.0"
    app_env: str = "development"
    debug: bool = False
    secret_key: str = "change-me-in-production-use-a-long-random-string"
    log_level: str = "INFO"
    max_upload_size_mb: int = 50
    upload_dir: str = "./uploads"
    allowed_origins: str = "http://localhost:5173,http://localhost:5174,http://localhost:3000"

    # ── Database ─────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://medrag:medrag@localhost:5432/medrag"

    # ── Vector Store ─────────────────────────────────────
    vector_store: str = "chroma"
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_collection: str = "medrag_chunks"

    # ── Embeddings ───────────────────────────────────────
    embedding_provider: str = "sentence_transformers"
    embedding_model: str = "all-MiniLM-L6-v2"
    # MedCPT dual-encoder settings
    medcpt_article_model: str = "ncbi/MedCPT-Article-Encoder"
    medcpt_query_model: str = "ncbi/MedCPT-Query-Encoder"
    medcpt_article_path: str = "./models/medcpt/article"
    medcpt_query_path: str = "./models/medcpt/query"
    medcpt_device: str = "auto"
    # Only needed when embedding_provider=openai
    openai_api_key: Optional[str] = None

    # ── LLM ──────────────────────────────────────────────
    # Supported providers: groq | huggingface_local | gemini (inactive)
    llm_provider: str = "groq"
    llm_model: str = "llama3-70b-8192"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 1500

    # ── Groq (fast cloud inference, no local model needed) ──
    groq_api_key: Optional[str] = None
    groq_model: str = "qwen/qwen3.8-27b"

    # Provider-specific keys — never exposed to frontend
    gemini_api_key: Optional[str] = None      # LLM_PROVIDER=gemini (inactive)
    llm_api_key: Optional[str] = None         # legacy / openai fallback
    ollama_base_url: str = "http://localhost:11434"

    # ── Local LLM (Hugging Face, no API key) ─────────────────────────────
    local_llm_model: str = "google/flan-t5-base"
    local_llm_path: str = "./models/llm"
    local_llm_device: str = "auto"
    local_llm_temperature: float = 0.1
    local_llm_max_new_tokens: int = 256

    # ── Retrieval ─────────────────────────────────────────
    top_k_dense: int = 10
    top_k_bm25: int = 10
    top_k_final: int = 5
    rrf_k: int = 60

    # ── Reranking ─────────────────────────────────────────
    reranker_enabled: bool = False
    reranker_provider: str = "passthrough"
    reranker_model: str = "rerank-english-v3.0"
    cohere_api_key: Optional[str] = None

    # ── Chunking ──────────────────────────────────────────
    chunk_size: int = 400
    chunk_overlap: int = 80
    min_chunk_size: int = 50

    # ── Safety ────────────────────────────────────────────
    min_retrieval_score: float = 0.3
    min_evidence_chunks: int = 1

    @model_validator(mode="after")
    def _validate_chunking(self) -> "Settings":
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be greater than 0")
        if self.chunk_overlap < 0:
            raise ValueError("chunk_overlap must be >= 0")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")
        if self.min_chunk_size <= 0:
            raise ValueError("min_chunk_size must be greater than 0")
        return self

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def active_llm_key(self) -> Optional[str]:
        """Return the correct API key for the configured LLM provider."""
        if self.llm_provider == "gemini":
            return self.gemini_api_key
        return self.llm_api_key


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
