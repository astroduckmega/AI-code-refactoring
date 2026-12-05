"""
Centralized application configuration.

All environment-dependent values are read here, once, so the rest of the
codebase never touches `os.environ` directly. This keeps the app
12-factor-friendly and easy to configure per environment (dev / test / prod)
without code changes.
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App metadata ---
    PROJECT_NAME: str = "AI-Based Automatic Code Refactoring Platform"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # --- Security ---
    SECRET_KEY: str = "insecure-dev-key-change-me"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # --- Password reset email ---
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    FRONTEND_URL: str = "http://localhost:5173"
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30

    # --- Database ---
    DATABASE_URL: str = "sqlite:///./refactor.db"

    # --- CORS ---
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    # --- Code generation ---
    CODE_GENERATOR_BACKEND: str = "claude"  # "claude" | "codet5"
    ANTHROPIC_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.6-flash"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "poolside/laguna-s-2.1:free"
    CODET5_MODEL_NAME: str = "Salesforce/codet5p-220m"

    # --- Semantic analysis ---
    USE_GRAPHCODEBERT: bool = False
    GRAPHCODEBERT_MODEL_NAME: str = "microsoft/graphcodebert-base"

    # --- Remote ML Service (Modal) ---
    GRAPHCODEBERT_ENDPOINT_URL: str = ""
    CODET5_ENDPOINT_URL: str = ""
    ML_SERVICE_TOKEN: str = ""
    ML_REQUEST_TIMEOUT_SECONDS: float = 180.0

    # --- Uploads ---
    UPLOAD_DIR: str = "./static/uploads"
    MAX_UPLOAD_SIZE_MB: int = 5

    # --- Supported languages (extensible architecture) ---
    SUPPORTED_LANGUAGES: List[str] = ["python", "java"]
    LANGUAGE_EXTENSIONS: dict = {
        ".py": "python",
        ".java": "java",
        # Future support — parser/generator layers are already language-pluggable:
        ".cpp": "cpp",
        ".cc": "cpp",
        ".js": "javascript",
        ".ts": "typescript",
    }


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton — avoids re-parsing .env on every import."""
    return Settings()


settings = get_settings()
