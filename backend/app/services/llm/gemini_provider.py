"""
Gemini LLM provider using the official Google Gen AI SDK (google-genai).

Official usage:
    from google import genai
    client = genai.Client(api_key="YOUR_API_KEY")
    interaction = client.interactions.create(
        model="gemini-3.8-flash",
        input="..."
    )
    print(interaction.output_text)

Install:  pip install -U google-genai
"""

import asyncio
from typing import Optional

from app.core.logging import get_logger
from app.services.llm.base import LLMProvider, LLMResponse

logger = get_logger(__name__)

_MEDICAL_SYSTEM_PROMPT = (
    "You are a knowledgeable and careful medical document assistant. "
    "Answer questions using ONLY the provided document excerpts.\n"
    "Rules:\n"
    "1. Base every statement on the provided excerpts.\n"
    "2. Cite sources inline using [1], [2], etc.\n"
    "3. If the answer is not in the excerpts, say so clearly — do not invent information.\n"
    "4. Be concise and accurate.\n"
    "5. Always remind the user to consult a qualified healthcare professional."
)


class GeminiProvider(LLMProvider):
    """
    LLM provider backed by Google Gemini via the google-genai SDK.

    Uses client.interactions.create() per the official SDK documentation.
    The API key is read from GEMINI_API_KEY — never logged or returned to clients.
    """

    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int):
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._api_key = api_key   # private — never exposed
        self._client = None

    def _get_client(self):
        """Lazily initialise the Gemini client."""
        if self._client is None:
            try:
                from google import genai
                self._client = genai.Client(api_key=self._api_key)
            except ImportError:
                raise RuntimeError(
                    "google-genai is not installed. Run: pip install -U google-genai"
                )
        return self._client

    def is_ready(self) -> bool:
        return bool(self._api_key)

    @property
    def provider_name(self) -> str:
        return "gemini"

    async def generate(
        self,
        question: str,
        context: str,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """
        Call Gemini using interactions.create() and return the answer.
        Runs the synchronous SDK call in a thread so the event loop is not blocked.
        """
        effective_system = system_prompt or _MEDICAL_SYSTEM_PROMPT

        full_input = (
            f"{effective_system}\n\n"
            f"Document excerpts:\n\n{context}\n\n"
            f"Question: {question}\n\n"
            "Answer (cite sources with [1], [2] etc.):"
        )

        logger.info(
            "gemini.generate_start",
            model=self._model,
            prompt_chars=len(full_input),
        )

        def _call_sync() -> str:
            """Synchronous Gemini call — run inside asyncio.to_thread."""
            client = self._get_client()
            interaction = client.interactions.create(
                model=self._model,
                input=full_input,
            )
            return interaction.output_text or "No response generated."

        try:
            answer = await asyncio.to_thread(_call_sync)

            logger.info(
                "gemini.generate_done",
                model=self._model,
                answer_chars=len(answer),
            )

            return LLMResponse(
                answer=answer,
                model=self._model,
                provider=self.provider_name,
                metadata={"temperature": self._temperature},
            )

        except Exception as exc:
            err = str(exc)
            # Never log the key — sanitise error message
            logger.error("gemini.generate_error", error=err[:300])

            if any(k in err.upper() for k in ("API_KEY", "INVALID", "FORBIDDEN")):
                raise ValueError(
                    "GEMINI_API_KEY is invalid or expired. "
                    "Get a new key at https://aistudio.google.com/app/apikey"
                ) from exc
            if "401" in err or "403" in err:
                raise ValueError(
                    "Gemini authentication failed. Check GEMINI_API_KEY in backend/.env"
                ) from exc
            if "429" in err or "quota" in err.lower() or "rate" in err.lower():
                raise ValueError(
                    "Gemini rate limit exceeded. Wait a moment and try again."
                ) from exc
            if "404" in err or "not found" in err.lower():
                raise ValueError(
                    f"Gemini model '{self._model}' not found. "
                    "Check LLM_MODEL in backend/.env"
                ) from exc

            raise ValueError(f"Gemini call failed: {err[:200]}") from exc
