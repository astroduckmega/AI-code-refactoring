"""
Quality Evaluation Module.

Radon covers Python deeply (Maintainability Index, Halstead metrics,
Cyclomatic Complexity). Lizard is used as the cross-language layer (Java,
C++, JS, ...) for Cyclomatic Complexity / LOC / parameter counts, so the
same comparison endpoint works regardless of language — Radon's
Python-only metrics (MI, Halstead) are reported as 0 for non-Python files
with that noted in the raw payload, rather than faked.
"""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


class MetricsService:
    def compute(self, code: str, language: str) -> dict:
        if language == "python":
            return self._compute_python(code)
        return self._compute_generic(code, language)

    # ---- Python: Radon gives us everything ----
    def _compute_python(self, code: str) -> dict:
        from radon.complexity import cc_visit
        from radon.metrics import h_visit, mi_visit
        from radon.raw import analyze

        try:
            mi = mi_visit(code, multi=True)
        except Exception:
            mi = 0.0

        try:
            blocks = cc_visit(code)
            complexities = [b.complexity for b in blocks]
            avg_cc = sum(complexities) / len(complexities) if complexities else 0.0
        except Exception:
            avg_cc = 0.0
            complexities = []

        try:
            raw = analyze(code)
            loc = raw.loc
        except Exception:
            loc = code.count("\n") + 1

        try:
            h = h_visit(code)
            total = h.total
            volume, difficulty, effort = total.volume, total.difficulty, total.effort
        except Exception:
            volume = difficulty = effort = 0.0

        try:
            time_comp, space_comp = self._estimate_complexity(code, "python")
        except Exception:
            time_comp, space_comp = "O(1)", "O(1)"

        return {
            "maintainability_index": round(mi, 2),
            "avg_cyclomatic_complexity": round(avg_cc, 2),
            "lines_of_code": loc,
            "halstead_volume": round(volume, 2),
            "halstead_difficulty": round(difficulty, 2),
            "halstead_effort": round(effort, 2),
            "coupling_estimate": self._estimate_coupling(code),
            "cohesion_estimate": self._estimate_cohesion(code),
            "time_complexity": time_comp,
            "space_complexity": space_comp,
            "raw": {"per_function_complexity": [
                {"name": b.name, "complexity": b.complexity} for b in blocks
            ] if complexities else []},
        }

    # ---- other languages: Lizard (cross-language CC/LOC/params) ----
    def _compute_generic(self, code: str, language: str) -> dict:
        import lizard

        ext_map = {"java": ".java", "cpp": ".cpp", "javascript": ".js", "typescript": ".ts"}
        suffix = ext_map.get(language, ".txt")

        with tempfile.NamedTemporaryFile(mode="w", suffix=suffix, delete=False) as f:
            f.write(code)
            path = f.name

        try:
            analysis = lizard.analyze_file(path)
            functions = analysis.function_list
            avg_cc = (
                sum(fn.cyclomatic_complexity for fn in functions) / len(functions)
                if functions else 0.0
            )
            loc = analysis.nloc
        finally:
            Path(path).unlink(missing_ok=True)

        try:
            time_comp, space_comp = self._estimate_complexity(code, language)
        except Exception:
            time_comp, space_comp = "O(1)", "O(1)"

        return {
            "maintainability_index": 0.0,  # Radon-specific; not computed for non-Python
            "avg_cyclomatic_complexity": round(avg_cc, 2),
            "lines_of_code": loc,
            "halstead_volume": 0.0,
            "halstead_difficulty": 0.0,
            "halstead_effort": 0.0,
            "coupling_estimate": self._estimate_coupling(code),
            "cohesion_estimate": self._estimate_cohesion(code),
            "time_complexity": time_comp,
            "space_complexity": space_comp,
            "raw": {
                "note": "MI/Halstead are Radon (Python-only) metrics; not applicable here.",
                "per_function_complexity": [
                    {"name": fn.name, "complexity": fn.cyclomatic_complexity} for fn in functions
                ],
            },
        }

    # ---- lightweight structural proxies (documented as estimates) ----
    @staticmethod
    def _estimate_coupling(code: str) -> float:
        """Proxy: import/using statement count, normalized. A real coupling
        metric (e.g. CBO) needs whole-project resolution; this is a
        single-file estimate, explicitly labeled as such downstream."""
        import re
        imports = len(re.findall(r"^\s*(import|from|using|#include)\s", code, re.MULTILINE))
        return round(imports, 2)

    @staticmethod
    def _estimate_cohesion(code: str) -> float:
        """Proxy: ratio of methods that reference `self`/`this` (instance
        state) to total methods — a rough LCOM stand-in, not a replacement
        for a real cohesion metric computed over resolved class members."""
        import re
        methods = re.findall(r"def\s+\w+\s*\(.*?\)|(?:public|private|protected)\s+\w+\s+\w+\s*\(", code)
        if not methods:
            return 1.0
        self_refs = len(re.findall(r"\bself\.|this\.", code))
        return round(min(1.0, self_refs / max(1, len(methods))), 2)

    # ---- Complexity estimation (Time & Space) ----
    def _estimate_complexity(self, code: str, language: str) -> tuple[str, str]:
        if language == "python":
            return self._estimate_complexity_python(code)
        return self._estimate_complexity_generic(code)

    def _estimate_complexity_python(self, code: str) -> tuple[str, str]:
        import ast
        try:
            tree = ast.parse(code)
        except Exception:
            return self._estimate_complexity_generic(code)

        max_loop_depth = 0
        has_log_loop = False
        has_sort = False
        has_recursion = False
        branching_recursion = False
        auxiliary_allocations = 0
        nested_allocations = 0

        # Scan for sort calls
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                if func_name in ("sort", "sorted"):
                    has_sort = True

        functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        target_nodes = functions if functions else [tree]

        for scope in target_nodes:
            fn_loop_depth = 0
            fn_aux_alloc = False
            fn_nested_alloc = False
            recursive_calls = 0

            if hasattr(scope, "name"):
                for n in ast.walk(scope):
                    if isinstance(n, ast.Call):
                        if isinstance(n.func, ast.Name) and n.func.id == scope.name:
                            recursive_calls += 1

            if recursive_calls == 1:
                has_recursion = True
            elif recursive_calls > 1:
                has_recursion = True
                branching_recursion = True

            def check_loops(node, current_depth):
                nonlocal fn_loop_depth, has_log_loop
                is_loop = isinstance(node, (ast.For, ast.AsyncFor, ast.While))
                new_depth = current_depth + 1 if is_loop else current_depth
                if new_depth > fn_loop_depth:
                    fn_loop_depth = new_depth

                if isinstance(node, ast.While):
                    for sub in ast.walk(node):
                        if isinstance(sub, ast.AugAssign) and isinstance(sub.op, (ast.FloorDiv, ast.Div, ast.RShift)):
                            has_log_loop = True

                for child in ast.iter_child_nodes(node):
                    check_loops(child, new_depth)

            check_loops(scope, 0)
            if fn_loop_depth > max_loop_depth:
                max_loop_depth = fn_loop_depth

            for n in ast.walk(scope):
                if isinstance(n, (ast.ListComp, ast.DictComp, ast.SetComp)):
                    fn_aux_alloc = True
                    for sub in ast.iter_child_nodes(n):
                        if isinstance(sub, (ast.ListComp, ast.DictComp, ast.SetComp)):
                            fn_nested_alloc = True
                elif isinstance(n, ast.Call):
                    fname = (
                        n.func.id
                        if isinstance(n.func, ast.Name)
                        else (n.func.attr if isinstance(n.func, ast.Attribute) else "")
                    )
                    if fname in ("list", "dict", "set", "append", "extend"):
                        fn_aux_alloc = True

            if fn_nested_alloc:
                nested_allocations += 1
            elif fn_aux_alloc:
                auxiliary_allocations += 1

        # Determine Time Complexity
        if branching_recursion:
            time_comp = "O(2^n)"
        elif max_loop_depth >= 3:
            time_comp = f"O(n^{max_loop_depth})"
        elif max_loop_depth == 2:
            time_comp = "O(n^2)"
        elif max_loop_depth == 1:
            time_comp = "O(n log n)" if has_log_loop else "O(n)"
        elif has_sort:
            time_comp = "O(n log n)"
        elif has_recursion:
            time_comp = "O(n)"
        else:
            time_comp = "O(1)"

        # Determine Space Complexity
        if branching_recursion or has_recursion:
            space_comp = "O(n)"
        elif nested_allocations > 0 or (max_loop_depth >= 2 and auxiliary_allocations > 0):
            space_comp = "O(n^2)"
        elif auxiliary_allocations > 0:
            space_comp = "O(n)"
        else:
            space_comp = "O(1)"

        return time_comp, space_comp

    def _estimate_complexity_generic(self, code: str) -> tuple[str, str]:
        import re
        loop_pattern = re.compile(r"\b(for|while)\s*\(", re.MULTILINE)
        lines = code.splitlines()
        max_depth = 0
        current_depth = 0
        for line in lines:
            s = line.strip()
            if loop_pattern.search(s):
                current_depth += 1
                if current_depth > max_depth:
                    max_depth = current_depth
            if "}" in s:
                current_depth = max(0, current_depth - 1)

        time_comp = "O(1)"
        if max_depth >= 3:
            time_comp = f"O(n^{max_depth})"
        elif max_depth == 2:
            time_comp = "O(n^2)"
        elif max_depth == 1:
            time_comp = "O(n)"

        has_alloc = bool(re.search(r"\bnew\s+(ArrayList|HashMap|HashSet|LinkedList|List|Map|Set|int\[\]|String\[\])\b", code))
        space_comp = "O(n)" if has_alloc else "O(1)"
        return time_comp, space_comp

    def compare(self, before: dict, after: dict, before_smell_count: int, after_smell_count: int) -> dict:
        def pct_change(b, a, higher_is_better: bool) -> float:
            if b == 0:
                return 0.0
            change = ((a - b) / b) * 100
            return round(change if higher_is_better else -change, 2)

        improvement = {
            "maintainability_index": pct_change(before["maintainability_index"], after["maintainability_index"], True),
            "avg_cyclomatic_complexity": pct_change(before["avg_cyclomatic_complexity"], after["avg_cyclomatic_complexity"], False),
            "lines_of_code": pct_change(before["lines_of_code"], after["lines_of_code"], False),
            "halstead_effort": pct_change(before["halstead_effort"], after["halstead_effort"], False),
            "coupling_estimate": pct_change(before["coupling_estimate"], after["coupling_estimate"], False),
            "cohesion_estimate": pct_change(before["cohesion_estimate"], after["cohesion_estimate"], True),
        }
        smell_reduction = 0.0
        if before_smell_count > 0:
            smell_reduction = round(
                ((before_smell_count - after_smell_count) / before_smell_count) * 100, 2
            )
        return {
            "improvement": improvement,
            "smell_reduction_percentage": smell_reduction,
            "time_complexity_before": before.get("time_complexity", "O(1)"),
            "time_complexity_after": after.get("time_complexity", "O(1)"),
            "space_complexity_before": before.get("space_complexity", "O(1)"),
            "space_complexity_after": after.get("space_complexity", "O(1)"),
        }


metrics_service = MetricsService()
