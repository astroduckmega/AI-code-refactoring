"""OpenRouter-backed code generator using its OpenAI-compatible API."""
from __future__ import annotations

import json
import logging

import httpx

from app.core.config import settings
from app.modules.generation.base import CodeGenerator, GenerationResult

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are an expert software engineer performing automated refactoring.
Apply every planned operation and preserve behavior. Return ONLY one valid JSON object:
{"refactored_code":"the complete updated source as a string","explanation":"2-4 sentences"}
Do not return markdown fences or omit unchanged parts of the source."""


class OpenRouterGenerator(CodeGenerator):
    def generate(
        self,
        code: str,
        language: str,
        plan: list[dict],
        context: list[str] | None = None,
    ) -> GenerationResult:
        if not settings.OPENROUTER_API_KEY:
            raise RuntimeError("OPENROUTER_API_KEY is not set.")

        plan_text = "\n".join(
            f"- {op['op_type']} on '{op['target']}': {op['reason']}" for op in plan
        ) or "- general cleanup for readability and maintainability"
        context_block = ""
        if context:
            context_block = "\nRelated style context / error feedback:\n" + "\n---\n".join(context[:3]) + "\n"
        prompt = (
            f"Language: {language}\n\nPlanned refactoring operations:\n{plan_text}\n"
            f"{context_block}"
            f"\nOriginal source (return the complete refactored source):\n"
            f"```{language}\n{code}\n```"
        )
        try:
            response = httpx.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": settings.FRONTEND_URL,
                    "X-Title": settings.PROJECT_NAME,
                },
                json={
                    "model": settings.OPENROUTER_MODEL,
                    "messages": [
                        {"role": "system", "content": _SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.1,
                    "max_tokens": 4000,
                },
                timeout=120,
            )
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"].strip()
        except httpx.HTTPStatusError as exc:
            logger.warning("OpenRouter generation request failed: %s", exc)
            if exc.response.status_code == 401:
                raise RuntimeError(
                    "The OpenRouter API key is invalid or expired. Create a key at "
                    "openrouter.ai/keys and set OPENROUTER_API_KEY in backend/.env."
                ) from exc
            raise RuntimeError(
                f"OpenRouter rejected the request (HTTP {exc.response.status_code}). "
                "Check the model name and account limits."
            ) from exc
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning("OpenRouter generation request failed: %s", exc)
            raise RuntimeError(
                "OpenRouter code generation is unavailable. Check OPENROUTER_API_KEY "
                "and model availability."
            ) from exc

        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.startswith("json"):
                text = text[4:]
        try:
            parsed = json.loads(text.strip())
        except json.JSONDecodeError as exc:
            raise RuntimeError("OpenRouter returned an invalid refactoring response. Try again.") from exc

        refactored_code = parsed.get("refactored_code", "")
        if not refactored_code.strip():
            raise RuntimeError("OpenRouter returned empty refactored code. Try again.")

        return GenerationResult(
            refactored_code=refactored_code,
            explanation=parsed.get("explanation", "Applied the planned refactoring operations."),
            backend=f"openrouter ({settings.OPENROUTER_MODEL})",
        )