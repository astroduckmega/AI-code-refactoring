"""
Code Parsing Module.

Uses Tree-sitter to parse source into a concrete syntax tree, then reduces
that into two structures the rest of the pipeline consumes:

  - AST summary: functions, classes, parameter counts, per-function LOC —
    everything the smell detector and planner need, independent of language.
  - DFG summary: a simplified data-flow graph as (variable -> [use lines])
    def/use pairs, built by walking assignment and identifier nodes.

Adding a new language is a matter of adding its Tree-sitter grammar name to
`_TS_LANGUAGE_MAP` and, if its grammar node names differ, a small mapping in
`_NODE_NAMES` — no other module needs to change.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# Maps our internal language key -> tree_sitter_languages grammar name
_TS_LANGUAGE_MAP = {
    "python": "python",
    "java": "java",
    "cpp": "cpp",
    "javascript": "javascript",
    "typescript": "typescript",
}

# Grammar node type names differ slightly across languages; this table lets
# one parser implementation serve all of them.
_NODE_NAMES = {
    "python": {
        "function": {"function_definition"},
        "class": {"class_definition"},
        "identifier": {"identifier"},
        "assignment": {"assignment"},
        "call": {"call"},
        "params": "parameters",
    },
    "java": {
        "function": {"method_declaration", "constructor_declaration"},
        "class": {"class_declaration"},
        "identifier": {"identifier"},
        "assignment": {"assignment_expression", "variable_declarator"},
        "call": {"method_invocation"},
        "params": "formal_parameters",
    },
}
# cpp/js/ts fall back to a best-effort generic pass (see _generic_fallback)


@dataclass
class FunctionInfo:
    name: str
    start_line: int
    end_line: int
    param_count: int
    loc: int
    body_hash: str = ""
    body: str = ""


@dataclass
class ClassInfo:
    name: str
    start_line: int
    end_line: int
    method_count: int
    loc: int


@dataclass
class ParseResult:
    language: str
    total_lines: int
    source_code: str = ""
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    node_count: int = 0
    has_syntax_error: bool = False
    dfg: dict[str, list[int]] = field(default_factory=dict)  # variable -> lines used

    def to_ast_summary(self) -> dict:
        return {
            "language": self.language,
            "total_lines": self.total_lines,
            "node_count": self.node_count,
            "has_syntax_error": self.has_syntax_error,
            "functions": [f.__dict__ for f in self.functions],
            "classes": [c.__dict__ for c in self.classes],
        }

    def to_dfg_summary(self) -> dict:
        return {
            "variables_tracked": len(self.dfg),
            "def_use_pairs": self.dfg,
        }


class CodeParser:
    """Language-agnostic facade over Tree-sitter grammars."""

    def __init__(self):
        self._parser_cache: dict[str, object] = {}

    def _get_parser(self, language: str):
        if language in self._parser_cache:
            return self._parser_cache[language]
        try:
            from tree_sitter_languages import get_parser

            grammar_name = _TS_LANGUAGE_MAP.get(language)
            if grammar_name is None:
                raise ValueError(f"Unsupported language: {language}")
            parser = get_parser(grammar_name)
            self._parser_cache[language] = parser
            return parser
        except Exception as exc:  # pragma: no cover - depends on optional native lib
            logger.warning("Tree-sitter grammar unavailable for %s: %s", language, exc)
            return None

    def parse(self, code: str, language: str) -> ParseResult:
        source_bytes = code.encode("utf-8")
        total_lines = code.count("\n") + 1
        parser = self._get_parser(language)

        if parser is None:
            return self._generic_fallback(code, language, total_lines)

        tree = parser.parse(source_bytes)
        root = tree.root_node
        names = _NODE_NAMES.get(language)

        result = ParseResult(language=language, total_lines=total_lines, source_code=code)
        result.has_syntax_error = root.has_error

        def node_text(node) -> str:
            return source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")

        def count_nodes(node) -> int:
            n = 1
            for child in node.children:
                n += count_nodes(child)
            return n

        result.node_count = count_nodes(root)

        if names:
            self._walk_functions_and_classes(root, node_text, names, result)
            self._walk_dfg(root, node_text, names, result)
        else:
            self._generic_walk(root, node_text, result)

        return result

    # -- structured walk (python/java, extensible via _NODE_NAMES) --
    def _walk_functions_and_classes(self, node, node_text, names, result: ParseResult):
        for child in node.children:
            type_ = child.type
            if type_ in names["function"]:
                name_node = child.child_by_field_name("name")
                fn_name = node_text(name_node) if name_node else "<anonymous>"
                params_node = None
                for c in child.children:
                    if c.type == names["params"]:
                        params_node = c
                        break
                param_count = 0
                if params_node is not None:
                    param_count = max(0, len(
                        [p for p in params_node.children if p.type not in ("(", ")", ",")]
                    ))
                start, end = child.start_point[0] + 1, child.end_point[0] + 1
                body = node_text(child)
                result.functions.append(
                    FunctionInfo(
                        name=fn_name,
                        start_line=start,
                        end_line=end,
                        param_count=param_count,
                        loc=end - start + 1,
                        body_hash=self._normalized_hash(body),
                        body=body,
                    )
                )
            elif type_ in names["class"]:
                name_node = child.child_by_field_name("name")
                cls_name = node_text(name_node) if name_node else "<anonymous>"
                start, end = child.start_point[0] + 1, child.end_point[0] + 1
                method_count = sum(
                    1 for d in self._descendants(child) if d.type in names["function"]
                )
                result.classes.append(
                    ClassInfo(name=cls_name, start_line=start, end_line=end,
                               method_count=method_count, loc=end - start + 1)
                )
            self._walk_functions_and_classes(child, node_text, names, result)

    def _walk_dfg(self, node, node_text, names, result: ParseResult):
        """Simplified DFG: for every identifier, record the line it appears on
        under that variable's key. This approximates def-use chains well
        enough for duplicate/dead-variable heuristics without needing a full
        dataflow solver."""
        for child in self._descendants(node):
            if child.type in names["identifier"]:
                text = node_text(child)
                if not text or not text[0].isalpha():
                    continue
                line = child.start_point[0] + 1
                result.dfg.setdefault(text, [])
                if line not in result.dfg[text]:
                    result.dfg[text].append(line)

    @staticmethod
    def _descendants(node):
        stack = list(node.children)
        while stack:
            n = stack.pop()
            yield n
            stack.extend(n.children)

    @staticmethod
    def _normalized_hash(body: str) -> str:
        """Whitespace/signature-insensitive hash used for duplicate-code
        detection: strips signature header and whitespace so function name
        differences don't hide identical logic bodies."""
        import hashlib
        import re
        cleaned = re.sub(r"^\s*(?:def\s+\w+|[\w<>\[\]\s]+\s+\w+)\s*\([^)]*\)\s*[:{]?", "", body, count=1)
        normalized = "".join(cleaned.split())
        return hashlib.sha1(normalized.encode("utf-8")).hexdigest()

    # -- generic fallback for languages without a structured node map yet --
    def _generic_walk(self, root, node_text, result: ParseResult):
        for child in self._descendants(root):
            if "function" in child.type or "method" in child.type:
                start, end = child.start_point[0] + 1, child.end_point[0] + 1
                body = node_text(child)
                result.functions.append(
                    FunctionInfo(
                        name=child.type, start_line=start, end_line=end,
                        param_count=0, loc=end - start + 1,
                        body_hash=self._normalized_hash(body),
                        body=body,
                    )
                )
            if "class" in child.type:
                start, end = child.start_point[0] + 1, child.end_point[0] + 1
                result.classes.append(
                    ClassInfo(name=child.type, start_line=start, end_line=end,
                               method_count=0, loc=end - start + 1)
                )

    def _generic_fallback(self, code: str, language: str, total_lines: int) -> ParseResult:
        """Used only if the Tree-sitter grammar failed to load (e.g. native
        lib missing in this environment). Regex-based, coarser, but keeps
        the pipeline functional end to end."""
        import re

        result = ParseResult(language=language, total_lines=total_lines, source_code=code, node_count=0)
        patterns = {
            "python": re.compile(r"^\s*def\s+(\w+)\s*\(([^)]*)\)", re.MULTILINE),
            "java": re.compile(
                r"^\s*(?:public|private|protected|static|\s)*[\w<>\[\]]+\s+(\w+)\s*\(([^)]*)\)\s*\{",
                re.MULTILINE,
            ),
        }
        pattern = patterns.get(language, patterns["python"])
        lines = code.split("\n")
        matches = list(pattern.finditer(code))
        for i, m in enumerate(matches):
            start_line = code[: m.start()].count("\n") + 1
            end_line = matches[i + 1].start() if i + 1 < len(matches) else len(code)
            end_line = code[:end_line].count("\n") + 1 if i + 1 < len(matches) else total_lines
            params = [p for p in m.group(2).split(",") if p.strip()]
            body = "\n".join(lines[start_line - 1:end_line])
            result.functions.append(
                FunctionInfo(
                    name=m.group(1), start_line=start_line, end_line=end_line,
                    param_count=len(params), loc=max(1, end_line - start_line + 1),
                    body_hash=self._normalized_hash(body),
                    body=body,
                )
            )
        class_pattern = re.compile(r"^\s*class\s+(\w+)", re.MULTILINE)
        for m in class_pattern.finditer(code):
            start_line = code[: m.start()].count("\n") + 1
            result.classes.append(
                ClassInfo(name=m.group(1), start_line=start_line, end_line=total_lines,
                           method_count=0, loc=total_lines - start_line + 1)
            )
        return result


code_parser = CodeParser()
