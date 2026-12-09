"""
LLM provider abstraction layer.

Usage:
    from app.services.llm import get_llm_provider
    provider = get_llm_provider()
    answer = await provider.generate(question, context_chunks, doc_names)
"""

from app.services.llm.base import LLMProvider, LLMResponse
from app.services.llm.factory import get_llm_provider

__all__ = ["LLMProvider", "LLMResponse", "get_llm_provider"]
