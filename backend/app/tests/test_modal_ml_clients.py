"""Unit tests for Modal remote ML clients and rate-limit fallbacks."""
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.core.config import settings
from app.modules.generation.codet5_generator import CodeT5Generator
from app.modules.semantic.graphcodebert_service import GraphCodeBertService


def _mock_response(status_code: int, json_data: dict | None = None, text: str = ""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    if json_data is not None:
        resp.json.return_value = json_data
    return resp


def test_graphcodebert_remote_embed_and_duplicates(monkeypatch):
    monkeypatch.setattr(settings, "USE_GRAPHCODEBERT", True)
    monkeypatch.setattr(settings, "GRAPHCODEBERT_ENDPOINT_URL", "https://example.modal.run/embed")
    monkeypatch.setattr(settings, "ML_SERVICE_TOKEN", "secret-tok")

    svc = GraphCodeBertService()
    fn1 = SimpleNamespace(name="calc_a", body="def calc_a(x): return x + 1", loc=1)
    fn2 = SimpleNamespace(name="calc_b", body="def calc_b(y): return y + 1", loc=1)
    fn3 = SimpleNamespace(name="other", body="def other(): print('hi')", loc=1)

    fake_embeds = [
        [1.0, 0.0, 0.0],
        [0.99, 0.1, 0.0],
        [0.0, 0.0, 1.0],
    ]

    with patch("app.modules.semantic.graphcodebert_service.httpx.post") as mock_post:
        mock_post.return_value = _mock_response(200, {"embeddings": fake_embeds, "dimension": 3})
        dups = svc.detect_semantic_duplicates([fn1, fn2, fn3], threshold=0.85)

    assert len(dups) == 1
    assert dups[0]["fn1"] == "calc_a"
    assert dups[0]["fn2"] == "calc_b"
    assert dups[0]["similarity"] >= 0.85
    sent_headers = mock_post.call_args.kwargs["headers"]
    assert sent_headers["Authorization"] == "Bearer secret-tok"


def test_graphcodebert_rate_limit_logs_warning_and_falls_back(monkeypatch, caplog):
    monkeypatch.setattr(settings, "USE_GRAPHCODEBERT", True)
    monkeypatch.setattr(settings, "GRAPHCODEBERT_ENDPOINT_URL", "https://example.modal.run/embed")

    svc = GraphCodeBertService()
    fn1 = SimpleNamespace(name="a", body="def a(): return 1", loc=1)
    fn2 = SimpleNamespace(name="b", body="def b(): return 2", loc=1)

    with caplog.at_level(logging.WARNING):
        with patch("app.modules.semantic.graphcodebert_service.httpx.post") as mock_post:
            mock_post.return_value = _mock_response(429, text="Too Many Requests")
            dups = svc.detect_semantic_duplicates([fn1, fn2])
            ctx = svc.find_context_functions("def target(): pass", ["c1", "c2", "c3"], top_k=2)

    assert dups == []
    assert ctx == ["c1", "c2"]
    assert "429" in caplog.text


def test_graphcodebert_network_error_falls_back_cleanly(monkeypatch, caplog):
    monkeypatch.setattr(settings, "USE_GRAPHCODEBERT", True)
    monkeypatch.setattr(settings, "GRAPHCODEBERT_ENDPOINT_URL", "https://example.modal.run/embed")

    svc = GraphCodeBertService()
    fn1 = SimpleNamespace(name="a", body="def a(): return 1", loc=1)
    fn2 = SimpleNamespace(name="b", body="def b(): return 2", loc=1)

    with caplog.at_level(logging.WARNING):
        with patch(
            "app.modules.semantic.graphcodebert_service.httpx.post",
            side_effect=httpx.ReadTimeout("timed out"),
        ):
            dups = svc.detect_semantic_duplicates([fn1, fn2])

    assert dups == []
    assert "timed out" in caplog.text


def test_codet5_remote_generate_and_rate_limit(monkeypatch):
    monkeypatch.setattr(settings, "CODET5_ENDPOINT_URL", "https://example.modal.run/generate")
    monkeypatch.setattr(settings, "ML_SERVICE_TOKEN", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")

    gen = CodeT5Generator()
    plan = [{"op_type": "extract_method", "target": "foo", "reason": "too long"}]

    with patch("app.modules.generation.codet5_generator.httpx.post") as mock_post:
        mock_post.return_value = _mock_response(200, {"refactored_code": "def foo():\n    return 42"})
        res = gen.generate("def foo(): return 40 + 2", "python", plan)

    assert res.backend == "codet5"
    assert res.refactored_code == "def foo():\n    return 42"

    with patch("app.modules.generation.codet5_generator.httpx.post") as mock_post:
        mock_post.return_value = _mock_response(429, text="rate limit")
        with pytest.raises(RuntimeError, match="429"):
            gen.generate("def foo(): return 40 + 2", "python", plan)


def test_codet5_falls_back_to_gemini_on_timeout(monkeypatch):
    monkeypatch.setattr(settings, "CODET5_ENDPOINT_URL", "https://example.modal.run/generate")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-gemini-key")

    gen = CodeT5Generator()
    plan = [{"op_type": "extract_method", "target": "foo", "reason": "too long"}]

    fake_gemini_result = SimpleNamespace(
        refactored_code="def foo():\n    return 42",
        explanation="Refactored via Gemini.",
        backend="gemini",
    )

    with patch(
        "app.modules.generation.codet5_generator.httpx.post",
        side_effect=httpx.ReadTimeout("timed out"),
    ):
        with patch(
            "app.modules.generation.gemini_generator.GeminiGenerator.generate",
            return_value=fake_gemini_result,
        ):
            res = gen.generate("def foo(): return 40 + 2", "python", plan)

    assert res.backend == "gemini"
    assert "Fallback from CodeT5+" in res.explanation
