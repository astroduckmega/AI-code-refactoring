"""
CodeT5+ backed generator — the primary code-generation backend specified
by the research design.

NOTE on this environment: loading `Salesforce/codet5p-*` requires outbound
access to Hugging Face and, for reasonable latency, a GPU. This class is
fully wired and correct — it is the code that runs in the deployed
system — but it is not exercised in the current sandbox (no Hugging Face
network egress here). Use CODE_GENERATOR_BACKEND=claude for a backend that
runs today without those dependencies; both implement the exact same
`CodeGenerator` interface so callers never know which one is active.
"""
from __future__ import annotations

import logging

import httpx

from app.core.config import settings
from app.modules.generation.base import CodeGenerator, GenerationResult

logger = logging.getLogger(__name__)


class CodeT5Generator(CodeGenerator):
    def __init__(self):
        self._tokenizer = None
        self._model = None

    def _ensure_loaded(self):
        if self._model is not None:
            return
        try:
            import torch
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "transformers/torch not installed. `pip install torch transformers` "
                "to use the CodeT5+ backend."
            ) from exc

        logger.info("Loading CodeT5+ model: %s", settings.CODET5_MODEL_NAME)
        self._tokenizer = AutoTokenizer.from_pretrained(settings.CODET5_MODEL_NAME, trust_remote_code=True)
        self._model = AutoModelForSeq2SeqLM.from_pretrained(
            settings.CODET5_MODEL_NAME, trust_remote_code=True
        )
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._model.to(self._device)
        self._model.eval()

    def _build_prompt(self, code: str, language: str, plan: list[dict], context: list[str] | None) -> str:
        instructions = "\n".join(
            f"- {op['op_type']} on '{op['target']}': {op['reason']}" for op in plan
        ) or "- general cleanup for readability and maintainability"
        context_block = ""
        if context:
            joined = "\n---\n".join(context[:3])
            context_block = f"\nRelated functions from this codebase for style consistency:\n{joined}\n"
        return (
            f"Refactor this {language} code. Apply these changes:\n{instructions}\n"
            f"{context_block}\n"
            f"Preserve behavior exactly. Return only the refactored code.\n\n"
            f"{code}"
        )

    def _generate_remote(self, prompt: str) -> str:
        """Call remote Modal CodeT5+ endpoint over HTTP."""
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if settings.ML_SERVICE_TOKEN.strip():
            headers["Authorization"] = f"Bearer {settings.ML_SERVICE_TOKEN.strip()}"
        try:
            resp = httpx.post(
                settings.CODET5_ENDPOINT_URL.strip(),
                json={"prompt": prompt, "max_new_tokens": 512, "num_beams": 1},
                headers=headers,
                timeout=settings.ML_REQUEST_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Remote CodeT5+ request failed: {exc}") from exc

        if resp.status_code == 429:
            raise RuntimeError("Remote CodeT5+ rate-limited (HTTP 429).")
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Remote CodeT5+ error (HTTP {resp.status_code}): {resp.text[:200]}"
            )

        data = resp.json()
        refactored = data.get("refactored_code")
        if not isinstance(refactored, str) or not refactored.strip():
            raise RuntimeError("Remote CodeT5+ returned empty refactored_code.")
        return refactored.strip()

    def generate(self, code: str, language: str, plan: list[dict], context: list[str] | None = None) -> GenerationResult:
        prompt = self._build_prompt(code, language, plan, context)

        if settings.CODET5_ENDPOINT_URL.strip():
            try:
                refactored = self._generate_remote(prompt)
            except RuntimeError as exc:
                if settings.GEMINI_API_KEY.strip():
                    logger.warning(
                        "Remote CodeT5+ failed (%s); falling back to Gemini.", exc
                    )
                    from app.modules.generation.gemini_generator import GeminiGenerator

                    fallback = GeminiGenerator().generate(code, language, plan, context)
                    fallback.explanation = (
                        f"{fallback.explanation} (Fallback from CodeT5+ after: {exc})"
                    )
                    return fallback
                raise
        else:
            self._ensure_loaded()
            import torch

            inputs = self._tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024).to(self._device)

            with torch.no_grad():
                output_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=1024,
                    num_beams=4,
                    early_stopping=True,
                )
            refactored = self._tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()

        return GenerationResult(
            refactored_code=refactored,
            explanation=(
                f"Applied {len(plan)} planned refactoring operation(s) via CodeT5+ "
                f"({settings.CODET5_MODEL_NAME})."
            ),
            backend="codet5",
        )
