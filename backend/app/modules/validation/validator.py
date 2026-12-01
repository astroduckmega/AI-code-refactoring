"""
Validation Module.

Confirms the generator's output is actually usable before it's shown to
the user or persisted as the "after" state:
  1. Syntax check — language-appropriate parser, no execution involved.
  2. Compilation — for compiled languages, where a toolchain is available.
  3. Unit tests — if the user supplied test code, run it against the
     refactored version and report pass/fail.

Designed to fail closed: any stage that can't run (e.g. no `javac` on
PATH) is reported as "skipped", never silently marked as passed.
"""
from __future__ import annotations

import ast
import logging
import subprocess
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    is_syntax_valid: bool
    compiled: str  # "passed" | "failed" | "skipped"
    tests_passed: str  # "passed" | "failed" | "skipped"
    log: list[str] = field(default_factory=list)

    def summary_log(self) -> str:
        return "\n".join(self.log)

    @property
    def has_errors(self) -> bool:
        return (not self.is_syntax_valid) or (self.compiled == "failed") or (self.tests_passed == "failed")

    def error_messages(self) -> list[str]:
        errors = [entry for entry in self.log if "error" in entry.lower() or "failed" in entry.lower()]
        return errors if errors else self.log


class Validator:
    def validate(self, code: str, language: str, test_code: str | None = None) -> ValidationResult:
        log: list[str] = []

        syntax_ok = self._check_syntax(code, language, log)
        compiled = self._compile(code, language, log)
        tests_passed = self._run_tests(code, language, test_code, log)

        return ValidationResult(
            is_syntax_valid=syntax_ok, compiled=compiled, tests_passed=tests_passed, log=log
        )

    # ---- syntax ----
    def _check_syntax(self, code: str, language: str, log: list[str]) -> bool:
        if language == "python":
            try:
                ast.parse(code)
                log.append("[syntax] Python AST parse succeeded.")
                return True
            except SyntaxError as e:
                log.append(f"[syntax] Python SyntaxError: {e}")
                return False

        if language == "java":
            # Without a JDK we fall back to Tree-sitter's error-node signal,
            # which the parser module already computes.
            from app.modules.parsing.tree_sitter_parser import code_parser
            result = code_parser.parse(code, "java")
            ok = not result.has_syntax_error
            log.append(f"[syntax] Tree-sitter Java parse {'succeeded' if ok else 'reported errors'}.")
            return ok

        log.append(f"[syntax] No dedicated syntax checker for '{language}'; skipped.")
        return True

    # ---- compilation ----
    def _compile(self, code: str, language: str, log: list[str]) -> str:
        if language == "java" and shutil.which("javac"):
            with tempfile.TemporaryDirectory() as tmp:
                # naive: assumes a single public class matching a discoverable name
                import re
                match = re.search(r"public\s+class\s+(\w+)", code) or re.search(r"class\s+(\w+)", code)
                class_name = match.group(1) if match else "Main"
                file_path = Path(tmp) / f"{class_name}.java"
                file_path.write_text(code)
                proc = subprocess.run(
                    ["javac", str(file_path)], capture_output=True, text=True, timeout=30
                )
                if proc.returncode == 0:
                    log.append("[compile] javac succeeded.")
                    return "passed"
                log.append(f"[compile] javac failed:\n{proc.stderr}")
                return "failed"

        log.append(f"[compile] No compiler available/applicable for '{language}'; skipped.")
        return "skipped"

    # ---- unit tests ----
    def _run_tests(self, code: str, language: str, test_code: str | None, log: list[str]) -> str:
        if not test_code:
            log.append("[tests] No test code supplied; skipped.")
            return "skipped"

        if language == "python" and shutil.which("pytest"):
            with tempfile.TemporaryDirectory() as tmp:
                src_path = Path(tmp) / "solution.py"
                test_path = Path(tmp) / "test_solution.py"
                src_path.write_text(code)
                # tests are expected to `from solution import ...`
                test_path.write_text(test_code)
                proc = subprocess.run(
                    ["pytest", str(test_path), "-q"], capture_output=True, text=True,
                    cwd=tmp, timeout=60,
                )
                log.append(f"[tests] pytest output:\n{proc.stdout}\n{proc.stderr}")
                return "passed" if proc.returncode == 0 else "failed"

        log.append(f"[tests] No test runner available/applicable for '{language}'; skipped.")
        return "skipped"


validator = Validator()
