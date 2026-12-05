"""
Code Smell Detection Module.

Combines the Tree-sitter AST summary with Lizard/Radon metrics to flag the
smell categories required by the spec. This is deliberately rule-based
(thresholds are configurable constants below) rather than ML-based: it's
fast, explainable, deterministic, and gives the LLM/CodeT5+ generator
concrete, auditable justification for each change it's asked to make.

Semantic duplicate detection can optionally be sharpened by GraphCodeBERT
embeddings (see modules/semantic) when USE_GRAPHCODEBERT is enabled; by
default it falls back to normalized structural hashing, which is what
`ParseResult.functions[*].body_hash` is for.
"""
from __future__ import annotations

import ast
import logging
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from app.modules.parsing.tree_sitter_parser import ParseResult
from app.modules.semantic.graphcodebert_service import graphcodebert_service

logger = logging.getLogger(__name__)

# --- Thresholds (research-tunable constants) ---
LONG_METHOD_LOC = 40
LARGE_CLASS_LOC = 300
LARGE_CLASS_METHODS = 15
TOO_MANY_PARAMS = 5
HIGH_CYCLOMATIC_COMPLEXITY = 10
HIGH_COGNITIVE_COMPLEXITY = 15
LCOM4_THRESHOLD = 2


@dataclass
class Smell:
    smell_type: str
    severity: str
    location: str
    message: str
    suggested_operation: str

    def to_dict(self) -> dict:
        return self.__dict__


class SmellDetector:
    def detect(self, parse_result: ParseResult, complexity_by_function: dict[str, float] | None = None) -> list[Smell]:
        smells: list[Smell] = []
        complexity_by_function = complexity_by_function or {}

        smells += self._long_methods(parse_result)
        smells += self._large_classes(parse_result)
        smells += self._too_many_parameters(parse_result)
        smells += self._high_complexity(parse_result, complexity_by_function)
        smells += self._cognitive_complexity(parse_result)
        smells += self._nested_loops(parse_result)
        smells += self._redundant_conditionals(parse_result)
        smells += self._duplicate_code(parse_result)
        smells += self._poor_naming(parse_result)
        smells += self._dead_code(parse_result)
        smells += self._coupling_and_cohesion(parse_result)
        smells += self._security_and_hygiene(parse_result)

        return smells

    # ---- individual detectors ----
    def _long_methods(self, pr: ParseResult) -> list[Smell]:
        return [
            Smell(
                "long_method", "high" if fn.loc > LONG_METHOD_LOC * 2 else "medium",
                fn.name,
                f"Method '{fn.name}' is {fn.loc} lines long (threshold: {LONG_METHOD_LOC}).",
                "extract_method",
            )
            for fn in pr.functions if fn.loc > LONG_METHOD_LOC
        ]

    def _large_classes(self, pr: ParseResult) -> list[Smell]:
        out = []
        for cls in pr.classes:
            if cls.loc > LARGE_CLASS_LOC or cls.method_count > LARGE_CLASS_METHODS:
                out.append(Smell(
                    "large_class", "high", cls.name,
                    f"Class '{cls.name}' has {cls.loc} lines and {cls.method_count} methods "
                    f"(thresholds: {LARGE_CLASS_LOC} lines / {LARGE_CLASS_METHODS} methods).",
                    "split_class",
                ))
        return out

    def _too_many_parameters(self, pr: ParseResult) -> list[Smell]:
        return [
            Smell(
                "excessive_parameters", "medium", fn.name,
                f"Method '{fn.name}' takes {fn.param_count} parameters (threshold: {TOO_MANY_PARAMS}).",
                "introduce_parameter_object",
            )
            for fn in pr.functions if fn.param_count > TOO_MANY_PARAMS
        ]

    def _high_complexity(self, pr: ParseResult, complexity_by_function: dict[str, float]) -> list[Smell]:
        out = []
        for fn in pr.functions:
            cc = complexity_by_function.get(fn.name)
            if cc is not None and cc > HIGH_CYCLOMATIC_COMPLEXITY:
                out.append(Smell(
                    "high_cyclomatic_complexity", "high" if cc > HIGH_CYCLOMATIC_COMPLEXITY * 1.5 else "medium",
                    fn.name,
                    f"Method '{fn.name}' has cyclomatic complexity {cc:.0f} "
                    f"(threshold: {HIGH_CYCLOMATIC_COMPLEXITY}).",
                    "simplify_conditional",
                ))
        return out

    def _cognitive_complexity(self, pr: ParseResult) -> list[Smell]:
        """Calculates cognitive complexity (nesting depth penalty + control flow increments)."""
        out = []
        for fn in pr.functions:
            body = getattr(fn, "body", "")
            if not body:
                continue
            cog_score = self._compute_cognitive_score(body, pr.language)
            if cog_score > HIGH_COGNITIVE_COMPLEXITY:
                out.append(Smell(
                    "high_cognitive_complexity",
                    "high" if cog_score > HIGH_COGNITIVE_COMPLEXITY * 1.6 else "medium",
                    fn.name,
                    f"Method '{fn.name}' has cognitive complexity of {cog_score} "
                    f"(threshold: {HIGH_COGNITIVE_COMPLEXITY}) due to deep control-flow nesting.",
                    "simplify_conditional",
                ))
        return out

    def _compute_cognitive_score(self, func_code: str, language: str) -> int:
        if language == "python":
            try:
                tree = ast.parse(func_code)
                score = 0

                def walk(node, nesting):
                    nonlocal score
                    for child in ast.iter_child_nodes(node):
                        if isinstance(child, (ast.If, ast.For, ast.While, ast.ExceptHandler)):
                            score += 1 + nesting
                            walk(child, nesting + 1)
                        elif isinstance(child, ast.BoolOp):
                            score += max(0, len(child.values) - 1)
                            walk(child, nesting)
                        elif isinstance(child, (ast.Break, ast.Continue)):
                            score += 1
                            walk(child, nesting)
                        else:
                            walk(child, nesting)

                walk(tree, 0)
                return score
            except Exception:
                pass

        # Language-agnostic indentation/token fallback
        score = 0
        nesting = 0
        for line in func_code.splitlines():
            s = line.strip()
            if any(s.startswith(k) for k in ("if ", "if(", "for ", "for(", "while ", "while(", "catch", "except")):
                score += 1 + nesting
                nesting += 1
            elif "&&" in s or "||" in s or " and " in s or " or " in s:
                score += 1
            if "}" in s:
                nesting = max(0, nesting - 1)
        return score

    def _redundant_conditionals(self, pr: ParseResult) -> list[Smell]:
        """Detects identical conditional checks repeated redundantly within the same scope."""
        out = []
        source = pr.source_code or ""
        if not source:
            return out

        if pr.language == "python":
            try:
                tree = ast.parse(source)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)):
                        body_stmts = getattr(node, "body", [])
                        conditions = []
                        for child in body_stmts:
                            if isinstance(child, ast.If):
                                cond_str = ast.unparse(child.test).strip()
                                conditions.append((cond_str, child.lineno))

                        counts = Counter([c[0] for c in conditions])
                        for cond, count in counts.items():
                            if count > 1:
                                lines = [c[1] for c in conditions if c[0] == cond]
                                scope_name = f"Method '{node.name}'" if hasattr(node, "name") else "top-level"
                                out.append(Smell(
                                    smell_type="redundant_conditional",
                                    severity="medium",
                                    location=f"{scope_name} (lines {', '.join(str(l) for l in lines)})",
                                    message=f"Condition '{cond}' is evaluated {count} times redundantly. Consolidate into a single conditional block.",
                                    suggested_operation="simplify_conditional",
                                ))
            except Exception as e:
                logger.debug("Python AST redundant conditional check failed: %s", e)

        elif pr.language == "java":
            pattern = re.compile(r"\bif\s*\(\s*([^)]+)\s*\)", re.MULTILINE)
            matches = []
            for lineno, line in enumerate(source.splitlines(), start=1):
                m = pattern.search(line)
                if m:
                    cond_clean = re.sub(r"\s+", " ", m.group(1).strip())
                    matches.append((cond_clean, lineno))
            counts = Counter([c[0] for c in matches])
            for cond, count in counts.items():
                if count > 1:
                    lines = [c[1] for c in matches if c[0] == cond]
                    out.append(Smell(
                        smell_type="redundant_conditional",
                        severity="medium",
                        location=f"lines {', '.join(str(l) for l in lines)}",
                        message=f"Condition '{cond}' is evaluated {count} times redundantly. Consolidate into a single conditional block.",
                        suggested_operation="simplify_conditional",
                    ))

        return out

    def _duplicate_code(self, pr: ParseResult) -> list[Smell]:
        out = []
        covered_pairs: set[tuple[str, str]] = set()

        # 1. Semantic clone detection via GraphCodeBERT when enabled
        if graphcodebert_service.enabled and len(pr.functions) > 1:
            try:
                semantic_dups = graphcodebert_service.detect_semantic_duplicates(pr.functions, threshold=0.85)
                for item in semantic_dups:
                    pair_key = tuple(sorted([item["fn1"], item["fn2"]]))
                    covered_pairs.add(pair_key)
                    sim = item["similarity"]
                    out.append(Smell(
                        "duplicate_code",
                        "high" if sim >= 0.92 else "medium",
                        f"{item['fn1']}, {item['fn2']}",
                        f"Methods '{item['fn1']}' and '{item['fn2']}' are semantically near-duplicates "
                        f"(cosine similarity: {sim:.2f}) according to GraphCodeBERT.",
                        "extract_shared_method",
                    ))
            except Exception as exc:
                logger.warning("Semantic duplicate detection failed: %s", exc)

        # 2. Structural normalized hash duplicate detection
        by_hash: dict[str, list[str]] = defaultdict(list)
        for fn in pr.functions:
            if fn.body_hash:
                by_hash[fn.body_hash].append(fn.name)

        for h, names in by_hash.items():
            if len(names) > 1:
                # Check if this pair was already covered by GraphCodeBERT
                pair_key = tuple(sorted([names[0], names[1]]))
                if pair_key not in covered_pairs:
                    out.append(Smell(
                        "duplicate_code", "medium", ", ".join(names),
                        f"Methods {names} are structurally near-identical.",
                        "extract_shared_method",
                    ))
        return out

    def _poor_naming(self, pr: ParseResult) -> list[Smell]:
        out = []
        bad = {"a", "b", "c", "x", "y", "z", "temp", "tmp", "data", "val", "obj", "foo", "bar"}
        for fn in pr.functions:
            if fn.name.lower() in bad or (len(fn.name) <= 2 and fn.name.isalpha()):
                out.append(Smell(
                    "poor_naming", "low", fn.name,
                    f"Method name '{fn.name}' is non-descriptive.",
                    "rename_identifier",
                ))
        return out

    def _dead_code(self, pr: ParseResult) -> list[Smell]:
        out = []
        if pr.language == "python" and pr.source_code:
            try:
                tree = ast.parse(pr.source_code)
                stored: dict[str, int] = {}
                loaded: set[str] = set()
                for node in ast.walk(tree):
                    if isinstance(node, ast.Name):
                        if isinstance(node.ctx, ast.Store):
                            stored.setdefault(node.id, getattr(node, "lineno", 1))
                        elif isinstance(node.ctx, ast.Load):
                            loaded.add(node.id)
                for var, line in stored.items():
                    if var not in loaded and not var.startswith("_") and len(var) > 2:
                        out.append(Smell(
                            "dead_code", "low", f"{var} (line {line})",
                            f"Variable '{var}' is assigned but never referenced again.",
                            "remove_dead_code",
                        ))
                return out[:10]
            except SyntaxError:
                pass

        excluded = (
            {c.name for c in pr.classes}
            | {f.name for f in pr.functions}
            | {p for f in pr.functions for p in getattr(f, "params", [])}
        )
        source_lines = (pr.source_code or "").splitlines()

        for var, lines in pr.dfg.items():
            if len(lines) != 1 or var.startswith("_") or len(var) <= 2 or var in excluded:
                continue
            line_no = lines[0]
            if pr.language == "java" and 1 <= line_no <= len(source_lines):
                line_text = source_lines[line_no - 1]
                # Only flag actual Java local variable declarations, not calls/types/fields
                if not re.search(
                    rf"\b(?:int|long|double|float|boolean|char|byte|short|String|var)\s+{re.escape(var)}\b(?!\s*\()",
                    line_text,
                ):
                    continue
            out.append(Smell(
                "dead_code", "low", f"{var} (line {line_no})",
                f"Variable '{var}' is assigned but never referenced again.",
                "remove_dead_code",
            ))
        return out[:10]  # cap noise for large files

    def _nested_loops(self, pr: ParseResult) -> list[Smell]:
        """Flag functions containing nested loops (potential O(n^2) complexity)."""
        out: list[Smell] = []
        if pr.language == "python":
            for fn in pr.functions:
                if not fn.body:
                    continue
                try:
                    tree = ast.parse(fn.body)
                except SyntaxError:
                    continue
                has_nested = False
                for node in ast.walk(tree):
                    if isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
                        for child in ast.iter_child_nodes(node):
                            if any(
                                isinstance(desc, (ast.For, ast.AsyncFor, ast.While))
                                for desc in ast.walk(child)
                            ):
                                has_nested = True
                                break
                    if has_nested:
                        break
                if has_nested:
                    out.append(Smell(
                        "nested_loops",
                        "medium",
                        fn.name,
                        f"Method '{fn.name}' contains nested loops (potential O(n^2) complexity) — "
                        "consider optimizing with a set/dict lookup or flattening.",
                        "optimize_nested_loops",
                    ))
        return out

    def _coupling_and_cohesion(self, pr: ParseResult) -> list[Smell]:
        """Calculates Lack of Cohesion in Methods (LCOM4) per class using field-method graph components."""
        out = []
        source = pr.source_code or ""
        lines = source.splitlines()

        for cls in pr.classes:
            cls_code = ""
            if source and cls.start_line <= len(lines):
                cls_code = "\n".join(lines[cls.start_line - 1 : min(cls.end_line, len(lines))])

            lcom4 = self._calculate_lcom4(cls.name, cls_code, pr.language)
            if lcom4 >= LCOM4_THRESHOLD:
                out.append(Smell(
                    "low_cohesion",
                    "high" if lcom4 >= 3 else "medium",
                    cls.name,
                    f"Class '{cls.name}' has an LCOM4 score of {lcom4} (contains {lcom4} disjoint "
                    "method-field clusters), indicating a violation of the Single Responsibility Principle.",
                    "split_class",
                ))
            elif cls.method_count >= 12:
                out.append(Smell(
                    "low_cohesion", "medium", cls.name,
                    f"Class '{cls.name}' has {cls.method_count} methods — review whether it "
                    "has more than one responsibility.",
                    "split_class",
                ))
        return out

    def _calculate_lcom4(self, class_name: str, class_code: str, language: str) -> int:
        """Computes LCOM4: number of connected components in the method-field access graph."""
        if not class_code:
            return 1

        if language == "python":
            try:
                tree = ast.parse(class_code)
                class_node = next((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)), None)
                if not class_node:
                    return 1

                methods = [
                    n for n in class_node.body
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and n.name not in ("__init__", "__del__", "__new__")
                ]
                if len(methods) <= 1:
                    return 1

                method_attrs: dict[str, set[str]] = {}
                for m in methods:
                    attrs = set()
                    for node in ast.walk(m):
                        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
                            attrs.add(node.attr)
                    method_attrs[m.name] = attrs

                method_names = [m.name for m in methods]
                adj: dict[str, set[str]] = {name: set() for name in method_names}
                for i in range(len(method_names)):
                    for j in range(i + 1, len(method_names)):
                        m1, m2 = method_names[i], method_names[j]
                        if (method_attrs[m1] & method_attrs[m2]) or (m2 in method_attrs[m1]) or (m1 in method_attrs[m2]):
                            adj[m1].add(m2)
                            adj[m2].add(m1)

                visited = set()
                components = 0
                for m in method_names:
                    if m not in visited:
                        components += 1
                        queue = [m]
                        visited.add(m)
                        while queue:
                            curr = queue.pop(0)
                            for neighbor in adj[curr]:
                                if neighbor not in visited:
                                    visited.add(neighbor)
                                    queue.append(neighbor)
                return components
            except Exception:
                return 1

        return 1

    def _security_and_hygiene(self, pr: ParseResult) -> list[Smell]:
        """Flags empty exception handlers, dangerous dynamic executions, hardcoded secrets, and SQL injection risks."""
        smells: list[Smell] = []
        source = pr.source_code or ""
        lines = source.splitlines()

        # 1. Empty Exception Handlers
        for i, line in enumerate(lines):
            stripped = line.strip()
            if (stripped.startswith("except ") or stripped == "except:") and stripped.endswith(":"):
                if i + 1 < len(lines):
                    next_stripped = lines[i + 1].strip()
                    if next_stripped in ("pass", "..."):
                        smells.append(Smell(
                            "empty_exception_handler", "medium", f"line {i + 1}",
                            f"Exception handler at line {i + 1} silently swallows errors ('{next_stripped}').",
                            "add_error_handling",
                        ))
            if "catch" in stripped and ("{}" in stripped or "/* ignore */" in stripped):
                smells.append(Smell(
                    "empty_exception_handler", "medium", f"line {i + 1}",
                    f"Catch block at line {i + 1} does not handle or log the exception.",
                    "add_error_handling",
                ))

        # 2. Dangerous Dynamic Execution
        eval_pattern = re.compile(r"\b(eval|exec|os\.system)\s*\((.*?)\)")
        for i, line in enumerate(lines):
            if eval_pattern.search(line):
                smells.append(Smell(
                    "dangerous_dynamic_exec", "high", f"line {i + 1}",
                    f"Dynamic execution construct ('{line.strip()[:40]}') at line {i + 1} poses severe security risks.",
                    "sanitize_execution",
                ))

        # 3. Hardcoded Secrets
        secret_pattern = re.compile(r"""(?i)(api[_-]?key|secret[_-]?key|password|jwt[_-]?token|auth[_-]?token)\s*=\s*['"]([a-zA-Z0-9_\-\.]{12,})['"]""")
        for i, line in enumerate(lines):
            m = secret_pattern.search(line)
            if m:
                val = m.group(2)
                if not any(dummy in val.lower() for dummy in ("your", "test", "fake", "placeholder", "changeme", "example")):
                    smells.append(Smell(
                        "hardcoded_secret", "high", f"line {i + 1}",
                        f"Possible hardcoded credential or secret key assigned to '{m.group(1)}' at line {i + 1}.",
                        "extract_to_env",
                    ))

        # 4. Insecure SQL Query String Formatting
        sql_pattern = re.compile(
            r"""(?i)(f['"].*?(SELECT|INSERT|UPDATE|DELETE)|(SELECT|INSERT|UPDATE|DELETE).*?(f['"]|%s|format\(|\+))"""
        )
        for i, line in enumerate(lines):
            if sql_pattern.search(line):
                smells.append(Smell(
                    "insecure_sql_query", "high", f"line {i + 1}",
                    f"Potential SQL injection: raw query construction using string formatting at line {i + 1}.",
                    "use_parameterized_query",
                ))

        return smells


smell_detector = SmellDetector()
