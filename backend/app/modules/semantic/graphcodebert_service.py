"""
Semantic Analysis Module — GraphCodeBERT.

GraphCodeBERT is an encoder, not a generator: its role in this pipeline is
producing dense semantic embeddings of functions, used for two things:

  1. Sharper duplicate/near-duplicate detection than structural hashing
     alone (catches semantically-equivalent code with different variable
     names or control-flow shape).
  2. Retrieval context for the generator: find the most semantically
     similar existing functions in the file/codebase so CodeT5+/Claude can
     keep naming and style consistent with the rest of the code.

Like CodeT5+, this requires Hugging Face network access to download
`microsoft/graphcodebert-base` on first use — not available in this
sandbox, so it's off by default (USE_GRAPHCODEBERT=false). When disabled,
`SmellDetector` falls back to the structural body-hash comparison in
tree_sitter_parser.py, and the generator runs without retrieval context.
"""
from __future__ import annotations

import logging
import math

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length vectors without numpy."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    denom = (norm_a * norm_b) or 1e-8
    return float(dot / denom)


class GraphCodeBertService:
    def __init__(self):
        self._tokenizer = None
        self._model = None
        self.enabled = settings.USE_GRAPHCODEBERT

    def _ensure_loaded(self):
        if self._model is not None:
            return
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "transformers/torch not installed. `pip install torch transformers`."
            ) from exc

        logger.info("Loading GraphCodeBERT: %s", settings.GRAPHCODEBERT_MODEL_NAME)
        self._tokenizer = AutoTokenizer.from_pretrained(settings.GRAPHCODEBERT_MODEL_NAME)
        self._model = AutoModel.from_pretrained(settings.GRAPHCODEBERT_MODEL_NAME)
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._model.to(self._device)
        self._model.eval()

    def _embed_remote(self, snippets: list[str]) -> list[list[float]]:
        """Call remote Modal GraphCodeBERT endpoint over HTTP."""
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if settings.ML_SERVICE_TOKEN.strip():
            headers["Authorization"] = f"Bearer {settings.ML_SERVICE_TOKEN.strip()}"
        try:
            resp = httpx.post(
                settings.GRAPHCODEBERT_ENDPOINT_URL.strip(),
                json={"snippets": snippets},
                headers=headers,
                timeout=settings.ML_REQUEST_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Remote GraphCodeBERT request failed: {exc}") from exc

        if resp.status_code == 429:
            raise RuntimeError("Remote GraphCodeBERT rate-limited (HTTP 429).")
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Remote GraphCodeBERT error (HTTP {resp.status_code}): {resp.text[:200]}"
            )

        data = resp.json()
        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(snippets):
            raise RuntimeError("Remote GraphCodeBERT returned invalid embeddings payload.")
        return embeddings

    def embed(self, snippets: list[str]) -> list[list[float]]:
        """Mean-pooled last-hidden-state embedding per snippet."""
        if not self.enabled:
            raise RuntimeError("GraphCodeBERT is disabled (USE_GRAPHCODEBERT=false).")
        if not snippets:
            return []
        if settings.GRAPHCODEBERT_ENDPOINT_URL.strip():
            return self._embed_remote(snippets)

        self._ensure_loaded()
        import torch

        embeddings: list[list[float]] = []
        with torch.no_grad():
            for snippet in snippets:
                inputs = self._tokenizer(
                    snippet, return_tensors="pt", truncation=True, max_length=512
                ).to(self._device)
                out = self._model(**inputs)
                pooled = out.last_hidden_state.mean(dim=1).squeeze(0).cpu().tolist()
                embeddings.append(pooled)
        return embeddings

    def most_similar(self, query: str, candidates: list[str], top_k: int = 3) -> list[tuple[str, float]]:
        """Returns [(candidate, cosine_similarity), ...] sorted descending."""
        if not candidates:
            return []
        all_embeds = self.embed([query] + candidates)
        query_vec, cand_vecs = all_embeds[0], all_embeds[1:]

        scored = sorted(
            (
                (candidates[i], _cosine_similarity(query_vec, cand_vecs[i]))
                for i in range(len(candidates))
            ),
            key=lambda x: x[1],
            reverse=True,
        )
        return scored[:top_k]

    def detect_semantic_duplicates(self, functions: list, threshold: float = 0.85) -> list[dict]:
        """Detect semantically equivalent or near-duplicate functions via embeddings.
        Catches Type-3 and Type-4 code clones where variable names or statements differ.
        """
        if not self.enabled or len(functions) < 2:
            return []

        valid_funcs = [f for f in functions if getattr(f, "body", "").strip()]
        if len(valid_funcs) < 2:
            return []

        try:
            snippets = [f.body for f in valid_funcs]
            embeddings = self.embed(snippets)

            duplicates = []
            for i in range(len(valid_funcs)):
                for j in range(i + 1, len(valid_funcs)):
                    sim = _cosine_similarity(embeddings[i], embeddings[j])
                    if sim >= threshold:
                        duplicates.append({
                            "fn1": valid_funcs[i].name,
                            "fn2": valid_funcs[j].name,
                            "similarity": round(sim, 3),
                            "loc1": getattr(valid_funcs[i], "loc", 0),
                            "loc2": getattr(valid_funcs[j], "loc", 0),
                        })
            return duplicates
        except Exception as exc:
            logger.warning("GraphCodeBERT semantic duplicate detection failed: %s", exc)
            return []

    def find_context_functions(self, target_code: str, candidate_codes: list[str], top_k: int = 2) -> list[str]:
        """Returns the most semantically relevant code snippets to feed to CodeT5+ as style/context guidance."""
        if not candidate_codes:
            return []
        if not self.enabled:
            return candidate_codes[:top_k]
        try:
            scored = self.most_similar(target_code, candidate_codes, top_k=top_k)
            return [cand for cand, _ in scored]
        except Exception as exc:
            logger.warning("GraphCodeBERT context retrieval failed: %s", exc)
            return candidate_codes[:top_k]


graphcodebert_service = GraphCodeBertService()
