"""Factory that returns the configured CodeGenerator implementation."""
from app.core.config import settings
from app.modules.generation.base import CodeGenerator

_instances: dict[str, CodeGenerator] = {}


def get_code_generator(backend: str | None = None) -> CodeGenerator:
    backend = backend or settings.CODE_GENERATOR_BACKEND

    if backend == "codet5":
        if "codet5" not in _instances:
            from app.modules.generation.codet5_generator import CodeT5Generator
            _instances["codet5"] = CodeT5Generator()
        return _instances["codet5"]
    elif backend == "claude":
        from app.modules.generation.claude_generator import ClaudeGenerator
        return ClaudeGenerator()
    elif backend == "gemini":
        from app.modules.generation.gemini_generator import GeminiGenerator
        return GeminiGenerator()
    elif backend == "openrouter":
        from app.modules.generation.openrouter_generator import OpenRouterGenerator
        return OpenRouterGenerator()
    else:
        raise ValueError(f"Unknown CODE_GENERATOR_BACKEND: {backend}")
