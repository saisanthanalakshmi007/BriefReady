"""Application settings loaded from environment variables (never hardcoded)."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Runtime configuration for the BriefReady API."""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    groq_reasoning_effort: str = "low"
    enable_groq_fallback: bool = False
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_request_chars: int = 8000
    min_request_chars: int = 5
    llm_timeout_seconds: int = 60
    overall_request_deadline_seconds: int = 68
    rate_limit_per_minute: int = 30

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
