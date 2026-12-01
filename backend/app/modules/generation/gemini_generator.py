"""Google Gemini-backed code generator using the hosted REST API."""
from __future__ import annotations

import json
import logging
import time

import httpx

from app.core.config import settings
from app.modules.generation.base import CodeGenerator, GenerationResult

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are an expert software engineer performing automated refactoring.
Apply exactly the planned operations and preserve behavior. Respond with ONLY one valid
JSON object with these keys:
{
  "refactored_code": "the complete updated source as a string",
  "explanation": "2-4 sentences on what changed and why"
}"""


class GeminiGenerator(CodeGenerator):
    def generate(
        self,
        code: str,
        language: str,
        plan: list[dict],
        context: list[str] | None = None,
    ) -> GenerationResult:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is not set.")

        plan_text = "\n".join(
            f"- {op['op_type']} on '{op['target']}': {op['reason']}" for op in plan
        ) or "- general cleanup for readability and maintainability"
        context_block = ""
        if context:
            context_block = "\nRelated functions:\n" + "\n---\n".join(context[:3])
        prompt = (
            f"{_SYSTEM_PROMPT}\n\nLanguage: {language}\n\n"
            f"Planned refactoring operations:\n{plan_text}{context_block}\n\n"
            f"Source code:\n```{language}\n{code}\n```"
        )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.GEMINI_MODEL}:generateContent"
        )
        request_body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.1,
                "maxOutputTokens": 8192,
            },
        }

        # Build fallback model chain to prevent outages when specific models hit high demand (503/429)
        candidate_models = [settings.GEMINI_MODEL, "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-flash-lite"]
        models_to_try = []
        for m in candidate_models:
            if m and m not in models_to_try:
                models_to_try.append(m)

        text = None
        used_model = settings.GEMINI_MODEL
        last_error = None

        for model_name in models_to_try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            response = None
            for attempt in range(2):
                try:
                    response = httpx.post(
                        url,
                        params={"key": settings.GEMINI_API_KEY},
                        json=request_body,
                        timeout=httpx.Timeout(120.0, connect=20.0, read=120.0, write=30.0),
                    )
                    if response.status_code == 200:
                        break
                    if response.status_code in {429, 500, 502, 503, 504}:
                        logger.warning(
                            "Gemini model '%s' returned status %d on attempt %d: %s",
                            model_name,
                            response.status_code,
                            attempt + 1,
                            response.text[:200],
                        )
                        time.sleep(2.0 * (attempt + 1))
                except httpx.TimeoutException as exc:
                    logger.warning("Gemini '%s' attempt %d timed out: %s", model_name, attempt + 1, exc)
                    time.sleep(1.5)

            if response is not None and response.status_code == 200:
                try:
                    data = response.json()
                    candidates = data.get("candidates", [])
                    if candidates and "content" in candidates[0]:
                        text = candidates[0]["content"]["parts"][0]["text"].strip()
                        used_model = model_name
                        break
                except (KeyError, IndexError, TypeError, ValueError) as parse_err:
                    last_error = parse_err
                    continue
            elif response is not None:
                last_error = RuntimeError(f"HTTP {response.status_code}: {response.text[:200]}")
            else:
                last_error = RuntimeError(f"Failed to connect to Gemini API using model '{model_name}'.")

        if not text:
            logger.error("All Gemini candidate models failed. Last error: %s", last_error)
            raise RuntimeError(
                f"Gemini code generation failed across available models ({', '.join(models_to_try)}): {last_error}"
            )

        # Safely extract code and explanation from response with multi-tier fallbacks
        clean_text = text.strip()
        parsed: dict[str, str] = {}

        # 1. Direct JSON parse
        try:
            parsed = json.loads(clean_text, strict=False)
        except Exception:
            pass

        # 2. Extract embedded JSON if markdown fences exist
        if not parsed or not parsed.get("refactored_code"):
            stripped = clean_text
            if stripped.startswith("```"):
                lines = stripped.splitlines()
                if lines and lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip().startswith("```"):
                    lines = lines[:-1]
                stripped = "\n".join(lines).strip()
                try:
                    parsed = json.loads(stripped, strict=False)
                except Exception:
                    pass

        # 3. Regex extraction for JSON keys (handles unescaped quotes/newlines/backslashes & key reordering)
        if not parsed or not parsed.get("refactored_code"):
            import re
            code = ""
            expl = ""

            curly_match = re.search(r"(\{.*\})", clean_text, re.DOTALL)
            if curly_match:
                try:
                    parsed = json.loads(curly_match.group(1), strict=False)
                except Exception:
                    pass

            if not parsed or not parsed.get("refactored_code"):
                rc_match = re.search(r'"refactored_code"\s*:\s*"(.*?)(?="\s*,\s*"\w+"|\s*\}\s*$)', clean_text, re.DOTALL)
                if rc_match:
                    try:
                        code = rc_match.group(1).encode().decode("unicode_escape", errors="replace")
                    except Exception:
                        code = rc_match.group(1).replace("\\n", "\n").replace('\\"', '"')

                exp_match = re.search(r'"explanation"\s*:\s*"(.*?)(?="\s*,\s*"\w+"|\s*\}\s*$)', clean_text, re.DOTALL)
                if exp_match:
                    try:
                        expl = exp_match.group(1).encode().decode("unicode_escape", errors="replace")
                    except Exception:
                        expl = exp_match.group(1)

                if code:
                    parsed = {"refactored_code": code, "explanation": expl or "Automated refactoring applied."}

        # 4. Fallback: if Gemini returned raw code or markdown code fence without JSON structure
        if not parsed or not parsed.get("refactored_code"):
            import re
            code_block_match = re.search(rf"```(?:{language})?\s*\n(.*?)\n```", clean_text, re.DOTALL)
            if code_block_match:
                extracted_code = code_block_match.group(1).strip()
                explanation_text = re.sub(r"```.*?```", "", clean_text, flags=re.DOTALL).strip()
                parsed = {
                    "refactored_code": extracted_code,
                    "explanation": explanation_text[:300] or "Automated refactoring applied.",
                }
            elif clean_text and not clean_text.startswith("{") and ("def " in clean_text or "class " in clean_text or "public " in clean_text):
                parsed = {
                    "refactored_code": clean_text,
                    "explanation": "Automated refactoring applied.",
                }

        refactored_code = parsed.get("refactored_code", "") if isinstance(parsed, dict) else ""
        explanation = parsed.get("explanation", "Automated refactoring applied.") if isinstance(parsed, dict) else "Automated refactoring applied."

        if not refactored_code.strip():
            logger.error("Failed to parse refactored code from Gemini response. Raw response: %s", clean_text[:500])
            raise RuntimeError("Gemini returned an invalid refactoring response format. Please try again.")

        return GenerationResult(
            refactored_code=refactored_code,
            explanation=explanation,
            backend=f"gemini ({used_model})",
        )

    def repair(
        self,
        code: str,
        language: str,
        validation_errors: list[str],
        plan: list[dict],
        context: list[str] | None = None,
    ) -> GenerationResult:
        error_context = [
            "Validation errors that must be fixed in this refactoring:\n" + "\n".join(validation_errors)
        ]
        if context:
            error_context.extend(context)
        repair_plan = [
            {
                "op_type": "fix_validation_errors",
                "target": "syntax/test suite",
                "reason": "Fix syntax, compilation, and test failures detected during validation.",
            }
        ] + plan
        return self.generate(code=code, language=language, plan=repair_plan, context=error_context)