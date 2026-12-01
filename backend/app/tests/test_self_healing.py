import pytest
from app.modules.generation.base import CodeGenerator, GenerationResult
from app.modules.validation.validator import validator


class MockFailingThenHealingGenerator(CodeGenerator):
    """Simulates a generator that initially generates syntax errors, but repairs them when error feedback is provided."""

    def __init__(self):
        self.call_count = 0

    def generate(self, code: str, language: str, plan: list[dict], context: list[str] | None = None) -> GenerationResult:
        self.call_count += 1
        # If error feedback is in context, generate valid code; otherwise produce broken syntax
        has_error_feedback = context and any("Validation errors" in c for c in context)
        if has_error_feedback or self.call_count > 1:
            return GenerationResult(
                refactored_code="def clean_func():\n    return 42\n",
                explanation="Successfully repaired syntax error.",
                backend="mock",
            )
        return GenerationResult(
            refactored_code="def broken_func(:\n    return\n",  # deliberate syntax error
            explanation="Initial broken attempt",
            backend="mock",
        )


def test_validation_result_error_detection():
    broken_code = "def broken(:\n    pass\n"
    res = validator.validate(broken_code, "python")
    assert res.has_errors is True
    assert res.is_syntax_valid is False
    assert len(res.error_messages()) > 0
    assert any("SyntaxError" in err for err in res.error_messages())


def test_self_healing_repair_mechanism():
    gen = MockFailingThenHealingGenerator()

    # 1. Initial generation produces broken syntax
    initial_res = gen.generate("def test(): pass", "python", [])
    validation = validator.validate(initial_res.refactored_code, "python")
    assert validation.has_errors is True

    # 2. Automated repair fed with validation errors
    repaired_res = gen.repair(
        code=initial_res.refactored_code,
        language="python",
        validation_errors=validation.error_messages(),
        plan=[],
    )
    new_validation = validator.validate(repaired_res.refactored_code, "python")
    assert new_validation.has_errors is False
    assert new_validation.is_syntax_valid is True
    assert "clean_func" in repaired_res.refactored_code
