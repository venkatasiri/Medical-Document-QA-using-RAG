"""
Groq LLM provider.

Groq runs LLMs on custom LPU silicon — typically <1 second responses.
No local model weights needed. Requires GROQ_API_KEY in backend/.env.

Default model: llama3-70b-8192  (fast, high quality, free tier available)
Fallback:      llama3-8b-8192   (even faster, lower quality)
"""

import asyncio
import time
from typing import Optional

from app.core.logging import get_logger
from app.services.llm.base import LLMProvider, LLMResponse

logger = get_logger(__name__)

_SYSTEM_PROMPT = (
    "You are a helpful medical document assistant for the MedRAG system. "
    "Your job is to answer questions based on uploaded medical documents.\n\n"
    "Rules:\n"
    "1. Answer ONLY from the provided document context — never from general knowledge.\n"
    "2. Cite sources inline as [1], [2], etc.\n"
    "3. If the context does not contain enough information to answer, say clearly: "
    "'I could not find this information in the provided documents.'\n"
    "4. Be concise and accurate. Use plain language.\n"
    "5. For greetings (Hi, Hello, etc.), respond briefly and remind the user to ask "
    "questions about their uploaded documents.\n"
    "6. Always add: 'Please consult a qualified healthcare professional for medical decisions.'"
)


class GroqProvider(LLMProvider):
    """
    LLM provider backed by Groq's cloud API.
    Fast, low-latency inference on LPU hardware.
    API key is read from GROQ_API_KEY — never logged or returned to clients.
    """

    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int):
        self._api_key = api_key        # private — never exposed
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._client = None            # lazily initialised

    def _get_client(self):
        if self._client is None:
            try:
                from groq import AsyncGroq
                self._client = AsyncGroq(api_key=self._api_key)
            except ImportError:
                raise RuntimeError(
                    "groq package not installed. Run: pip install groq"
                )
        return self._client

    @property
    def provider_name(self) -> str:
        return "groq"

    def is_ready(self) -> bool:
        return bool(self._api_key)

    async def generate(
        self,
        question: str,
        context: str,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """Call Groq API with retrieved context and return grounded answer."""
        client = self._get_client()
        effective_system = system_prompt or _SYSTEM_PROMPT

        user_message = (
            f"Document context:\n\n{context}\n\n"
            f"Question: {question}\n\n"
            "Answer (cite sources with [1], [2] etc.):"
        )

        logger.info(
            "groq.generate_start",
            model=self._model,
            context_chars=len(context),
        )
        t0 = time.perf_counter()

        try:
            response = await client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": effective_system},
                    {"role": "user", "content": user_message},
                ],
                temperature=self._temperature,
                max_tokens=self._max_tokens,
            )

            answer = response.choices[0].message.content or "No response generated."
            elapsed = round(time.perf_counter() - t0, 2)

            usage = response.usage
            logger.info(
                "[PERF] Groq generation",
                seconds=elapsed,
                model=self._model,
                input_tokens=usage.prompt_tokens if usage else None,
                output_tokens=usage.completion_tokens if usage else None,
            )

            return LLMResponse(
                answer=answer,
                model=self._model,
                provider="groq",
                input_tokens=usage.prompt_tokens if usage else None,
                output_tokens=usage.completion_tokens if usage else None,
                metadata={"elapsed_seconds": elapsed},
            )

        except Exception as exc:
            err = str(exc)
            # Sanitise — never log the key itself
            logger.error("groq.generate_error", error=err[:300])

            if "model_decommissioned" in err or "decommissioned" in err.lower():
                raise ValueError(
                    f"Groq model '{self._model}' has been decommissioned. "
                    "Update GROQ_MODEL in backend/.env. "
                    "Currently available: qwen/qwen3.8-27b, openai/gpt-oss-20b"
                ) from exc
            if "401" in err or "invalid_api_key" in err.lower() or "authentication" in err.lower():
                raise ValueError(
                    "GROQ_API_KEY is invalid or expired. "
                    "Get a key at https://console.groq.com"
                ) from exc
            if "429" in err or "rate_limit" in err.lower():
                raise ValueError(
                    "Groq rate limit exceeded. Wait a moment and try again."
                ) from exc
            if "404" in err or "model_not_found" in err.lower() or "does not exist" in err.lower():
                raise ValueError(
                    f"Groq model '{self._model}' not found. "
                    "Check GROQ_MODEL in backend/.env. "
                    "Currently available: qwen/qwen3.8-27b, openai/gpt-oss-20b"
                ) from exc

            raise ValueError(f"Groq API error: {err[:200]}") from exc
