"""
Modal serverless GPU service for Refactro:
- GraphCodeBERT (`microsoft/graphcodebert-base`) embeddings via POST /embed
- CodeT5+ (`Salesforce/codet5p-220m`) refactoring generation via POST /generate

Deploy:
    pip install modal
    modal setup
    modal deploy ml_service/modal_app.py

Optional auth:
    modal secret create refactro-ml-secret ML_SERVICE_TOKEN=<your-secret-token>
"""
from __future__ import annotations

import os
import modal

try:
    from fastapi import Header, HTTPException
except ImportError:  # Allows `modal deploy` from a local env without fastapi installed
    def Header(default=None):  # type: ignore[misc]
        return default

    class HTTPException(Exception):  # type: ignore[no-redef]
        def __init__(self, status_code: int, detail: str):
            super().__init__(detail)

GRAPHCODEBERT_MODEL = "microsoft/graphcodebert-base"
CODET5_MODEL = "Salesforce/codet5p-220m"


def download_models() -> None:
    """Pre-download Hugging Face weights into the Modal image layer."""
    from transformers import AutoModel, AutoModelForSeq2SeqLM, AutoTokenizer

    AutoTokenizer.from_pretrained(GRAPHCODEBERT_MODEL)
    AutoModel.from_pretrained(GRAPHCODEBERT_MODEL)
    AutoTokenizer.from_pretrained(CODET5_MODEL, trust_remote_code=True)
    AutoModelForSeq2SeqLM.from_pretrained(CODET5_MODEL, trust_remote_code=True)


image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "torch==2.3.1",
        "transformers==4.42.3",
        "accelerate>=0.30.0",
        "fastapi[standard]>=0.111.0",
    )
    .run_function(download_models)
)

app = modal.App("refactro-ml", image=image)


def _verify_bearer_token(authorization: str | None) -> None:
    """If ML_SERVICE_TOKEN is set in the Modal environment, require matching Bearer auth."""
    expected = os.environ.get("ML_SERVICE_TOKEN", "").strip()
    if not expected:
        return
    from fastapi import HTTPException

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    provided = authorization[len("Bearer "):].strip()
    if provided != expected:
        raise HTTPException(status_code=403, detail="Invalid Bearer token")


@app.cls(cpu=4, memory=4096, scaledown_window=60)
class RefactroMLService:
    @modal.enter()
    def load_models(self) -> None:
        import torch
        from transformers import AutoModel, AutoModelForSeq2SeqLM, AutoTokenizer

        self.device = "cuda" if torch.cuda.is_available() else "cpu"

        self.gcb_tokenizer = AutoTokenizer.from_pretrained(GRAPHCODEBERT_MODEL)
        self.gcb_model = AutoModel.from_pretrained(GRAPHCODEBERT_MODEL).to(self.device)
        self.gcb_model.eval()

        self.ct5_tokenizer = AutoTokenizer.from_pretrained(CODET5_MODEL, trust_remote_code=True)
        self.ct5_model = AutoModelForSeq2SeqLM.from_pretrained(
            CODET5_MODEL, trust_remote_code=True
        ).to(self.device)
        self.ct5_model.eval()

    @modal.fastapi_endpoint(method="POST")
    def embed(self, payload: dict, authorization: str | None = Header(default=None)) -> dict:
        """Compute mean-pooled GraphCodeBERT embeddings for a list of code snippets."""
        _verify_bearer_token(authorization)
        import torch

        snippets = payload.get("snippets") or []
        if not snippets:
            return {"embeddings": [], "dimension": 0}

        embeddings: list[list[float]] = []
        with torch.no_grad():
            for snippet in snippets:
                inputs = self.gcb_tokenizer(
                    snippet, return_tensors="pt", truncation=True, max_length=512
                ).to(self.device)
                out = self.gcb_model(**inputs)
                pooled = out.last_hidden_state.mean(dim=1).squeeze(0).cpu().tolist()
                embeddings.append(pooled)

        dim = len(embeddings[0]) if embeddings else 0
        return {"embeddings": embeddings, "dimension": dim}

    @modal.fastapi_endpoint(method="POST")
    def generate(self, payload: dict, authorization: str | None = Header(default=None)) -> dict:
        """Run CodeT5+ seq2seq refactoring generation."""
        _verify_bearer_token(authorization)
        import torch

        prompt = payload.get("prompt", "")
        max_new_tokens = int(payload.get("max_new_tokens", 512))
        num_beams = int(payload.get("num_beams", 1))

        inputs = self.ct5_tokenizer(
            prompt, return_tensors="pt", truncation=True, max_length=1024
        ).to(self.device)

        with torch.no_grad():
            output_ids = self.ct5_model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                num_beams=num_beams,
                early_stopping=num_beams > 1,
            )

        refactored = self.ct5_tokenizer.decode(output_ids[0], skip_special_tokens=True)
        return {"refactored_code": refactored.strip()}
