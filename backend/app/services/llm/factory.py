"""
LLM provider factory.

Reads LLM_PROVIDER from settings and returns the correct LLMProvider instance.
To add a new provider: implement LLMProvider, then add a branch here.
"""

from functools import lru_cache

from app.core.logging import get_logger
from app.services.llm.base import LLMProvider

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider:
    """
    Return a cached LLMProvider instance for the configured backend.
    Supported values for LLM_PROVIDER: huggingface_local | gemini (inactive)
    """
    from app.core.config import get_settings
    settings = get_settings()

    provider = settings.llm_provider.lower()
    logger.info("llm.provider_init", provider=provider, model=settings.llm_model)

    if provider == "groq":
        from app.services.llm.groq_provider import GroqProvider
        return GroqProvider(
            api_key=settings.groq_api_key or "",
            model=settings.groq_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )

    if provider == "huggingface_local":
        from app.services.llm.local_hf_provider import LocalHFProvider
        return LocalHFProvider(
            model_path=settings.local_llm_path,
            model_name=settings.local_llm_model,
            device=settings.local_llm_device,
            temperature=settings.local_llm_temperature,
            max_new_tokens=settings.local_llm_max_new_tokens,
        )

    # Gemini kept as inactive stub — do not use by default
    if provider == "gemini":
        from app.services.llm.gemini_provider import GeminiProvider
        return GeminiProvider(
            api_key=settings.gemini_api_key or "",
            model=settings.llm_model,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
        )

    if provider == "openai":
        raise NotImplementedError(
            "OpenAI provider is not implemented. Set LLM_PROVIDER=huggingface_local."
        )

    if provider == "ollama":
        raise NotImplementedError(
            "Ollama provider is not implemented. Set LLM_PROVIDER=huggingface_local."
        )

    raise ValueError(
        f"Unknown LLM_PROVIDER='{settings.llm_provider}'. "
        "Supported: huggingface_local"
    )
