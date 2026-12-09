"""
Local Hugging Face LLM provider.

Uses google/flan-t5-base (T5ForConditionalGeneration) running entirely on
local CPU. No external API calls, no API keys required.
"""

import asyncio
import os
import time
from typing import Optional

# Lazy imports — these are only needed when _load_model() is called,
# but we import them at module level so test mocks can patch them here.
try:
    from transformers import T5ForConditionalGeneration, AutoTokenizer
except ImportError:
    T5ForConditionalGeneration = None  # type: ignore[assignment,misc]
    AutoTokenizer = None  # type: ignore[assignment]

from app.core.logging import get_logger
from app.services.llm.base import LLMProvider, LLMResponse

logger = get_logger(__name__)


class LocalHFProvider(LLMProvider):
    """
    LLM provider that runs google/flan-t5-base locally via Hugging Face
    Transformers. No API key required. CPU-safe.
    """

    def __init__(
        self,
        model_path: str,
        model_name: str,
        device: str,
        temperature: float,
        max_new_tokens: int,
    ) -> None:
        self._model_path = model_path
        self._model_name = model_name
        self._device = device
        self._temperature = temperature
        self._max_new_tokens = max_new_tokens
        self._tokenizer = None   # lazy
        self._model = None       # lazy

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _resolve_device(self) -> str:
        import torch
        if self._device == "auto":
            return "cuda" if torch.cuda.is_available() else "cpu"
        return self._device

    def _load_model(self) -> None:
        """Load tokenizer + model once. Idempotent."""
        if self._model is not None:
            return

        import torch

        if AutoTokenizer is None or T5ForConditionalGeneration is None:
            raise ValueError(
                "transformers is not installed. Run: pip install transformers"
            )

        device = self._resolve_device()

        # Resolve load path: prefer local copy, fall back to HF hub
        load_path = self._model_path
        if not os.path.isfile(os.path.join(load_path, "config.json")):
            load_path = self._model_name
            logger.warning(
                "local_hf.model_not_local",
                model=self._model_name,
                hint="Run: python scripts/download_models.py",
            )

        logger.info("[MODEL] LocalHF loading", model=load_path, device=device)
        try:
            self._tokenizer = AutoTokenizer.from_pretrained(load_path)
            self._model = T5ForConditionalGeneration.from_pretrained(
                load_path, torch_dtype=torch.float32
            )
            self._model.to(device)
            self._model.eval()
            logger.info(
                "[MODEL] LocalHF loaded",
                model=self._model_name,
                device=device,
            )
        except FileNotFoundError as exc:
            raise ValueError(
                "Local LLM models not found. Run: python scripts/download_models.py"
            ) from exc
        except RuntimeError as exc:
            err = str(exc).lower()
            if "out of memory" in err or "cannot allocate" in err:
                raise ValueError(
                    "Insufficient RAM to load local LLM. "
                    "Close other applications and retry."
                ) from exc
            raise ValueError(f"Failed to load local LLM: {exc}") from exc
        except Exception as exc:
            logger.error(
                "local_hf.load_error",
                error=str(exc)[:300],
            )
            raise ValueError(f"Failed to load local LLM: {exc}") from exc

    # ── LLMProvider interface ─────────────────────────────────────────────────

    @property
    def provider_name(self) -> str:
        return "huggingface_local"

    def is_ready(self) -> bool:
        return self._model is not None

    async def generate(
        self,
        question: str,
        context: str,
        system_prompt: Optional[str] = None,
    ) -> LLMResponse:
        """Generate a grounded answer from context. Runs inference in a thread."""
        self._load_model()

        # Flan-T5 was trained on NLI/QA formats — use a short, direct format.
        # Truncate context to ~300 chars per chunk to fit the 512-token limit.
        # Format: question first so it survives truncation.
        short_context = context[:1800]  # ~450 tokens at ~4 chars/token
        prompt = (
            f"Answer the question based only on the given context. "
            f"If the context doesn't contain the answer, say 'Not found in documents'.\n\n"
            f"Context: {short_context}\n\n"
            f"Question: {question}\n\n"
            f"Answer:"
        )

        t0 = time.perf_counter()

        def _run_inference() -> str:
            import torch
            device = self._resolve_device()
            inputs = self._tokenizer(
                prompt,
                return_tensors="pt",
                max_length=512,
                truncation=True,
            )
            inputs = {k: v.to(device) for k, v in inputs.items()}
            with torch.no_grad():
                outputs = self._model.generate(
                    **inputs,
                    max_new_tokens=self._max_new_tokens,
                    do_sample=False,
                    num_beams=4,
                    early_stopping=True,
                    no_repeat_ngram_size=3,
                )
            decoded = self._tokenizer.decode(outputs[0], skip_special_tokens=True)
            # flan-t5 sometimes echoes the prompt — strip it
            if "Answer:" in decoded:
                decoded = decoded.split("Answer:")[-1].strip()
            return decoded if decoded.strip() else "Not found in documents."

        answer = await asyncio.to_thread(_run_inference)
        elapsed = round(time.perf_counter() - t0, 2)
        logger.info(
            "[PERF] LocalHF generation",
            seconds=elapsed,
            model=self._model_name,
        )

        return LLMResponse(
            answer=answer,
            model=self._model_name,
            provider="huggingface_local",
        )
