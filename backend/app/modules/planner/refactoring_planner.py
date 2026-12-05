"""
Refactoring Planner Module.

Takes the smell list from the detector and produces an ordered sequence of
RefactoringOperation objects. Ordering matters: e.g. extracting methods
before renaming reduces the chance the generator re-does work, and
structural changes (split_class) are planned before local ones (rename)
so the generator has the full shape of the target design up front.

This is the seam where a future Reinforcement-Learning-based planner (see
README > Future Work) would slot in: swap `RefactoringPlanner.plan()` for a
learned policy that takes the same smell list + metrics as state and
outputs the same RefactoringOperation sequence as action — the rest of the
pipeline (generation, validation, metrics) doesn't need to change.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.modules.smell_detection.detector import Smell

# Static priority table: lower number = planned earlier.
# Structural/global changes before local/cosmetic ones.
_OP_PRIORITY = {
    "sanitize_execution": 1,
    "extract_to_env": 1,
    "use_parameterized_query": 1,
    "split_class": 2,
    "extract_shared_method": 3,
    "extract_method": 4,
    "add_error_handling": 4,
    "simplify_conditional": 5,
    "optimize_nested_loops": 5,
    "introduce_parameter_object": 6,
    "remove_dead_code": 7,
    "rename_identifier": 8,
}

_SEVERITY_WEIGHT = {"high": 0, "medium": 1, "low": 2}


@dataclass
class RefactoringOperation:
    op_type: str
    target: str
    reason: str
    priority: int

    def to_dict(self) -> dict:
        return self.__dict__


class RefactoringPlanner:
    def plan(self, smells: list[Smell]) -> list[RefactoringOperation]:
        ops = [
            RefactoringOperation(
                op_type=s.suggested_operation,
                target=s.location,
                reason=s.message,
                priority=_OP_PRIORITY.get(s.suggested_operation, 99),
            )
            for s in smells
        ]
        # sort by (operation priority, severity) so the most impactful,
        # most structural changes are proposed to the generator first
        severity_by_target = {s.location: _SEVERITY_WEIGHT.get(s.severity, 1) for s in smells}
        ops.sort(key=lambda o: (o.priority, severity_by_target.get(o.target, 1)))
        return self._deduplicate(ops)

    @staticmethod
    def _deduplicate(ops: list[RefactoringOperation]) -> list[RefactoringOperation]:
        seen = set()
        out = []
        for op in ops:
            key = (op.op_type, op.target)
            if key not in seen:
                seen.add(key)
                out.append(op)
        return out


refactoring_planner = RefactoringPlanner()
