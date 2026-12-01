"""
Code Generation Module — abstract interface.

Any generator backend (CodeT5+, Claude, a future fine-tuned in-house model)
implements this interface. Swapping backends is a one-line config change
(CODE_GENERATOR_BACKEND) and touches nothing else in the pipeline — routes,
validation, and metrics all depend only on this contract.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class GenerationResult:
    refactored_code: str
    explanation: str
    backend: str


class CodeGenerator(ABC):
    @abstractmethod
    def generate(self, code: str, language: str, plan: list[dict], context: list[str] | None = None) -> GenerationResult:
        """
        Args:
            code: original source.
            language: e.g. "python", "java".
            plan: ordered list of refactoring operations from the planner
                  (op_type, target, reason) — the generator's instructions.
            context: optional related code snippets (e.g. retrieved via
                  GraphCodeBERT similarity search) to keep style/naming
                  consistent with the rest of the codebase.
        """
        raise NotImplementedError

    def repair(
        self,
        code: str,
        language: str,
        validation_errors: list[str],
        plan: list[dict],
        context: list[str] | None = None,
    ) -> GenerationResult:
        """Self-healing repair: re-prompts the model with validation/compiler/test error tracebacks
        to fix failures while preserving planned refactoring behavior.
        """
        error_context = [f"Validation errors to resolve:\n" + "\n".join(validation_errors)]
        if context:
            error_context.extend(context)

        repair_plan = [{
            "op_type": "fix_validation_errors",
            "target": "source_code",
            "reason": f"Fix syntax/compiler/test errors: {'; '.join(validation_errors[:2])}",
        }] + plan
        return self.generate(code, language, repair_plan, context=error_context)
