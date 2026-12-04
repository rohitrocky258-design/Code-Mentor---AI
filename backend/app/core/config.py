"""Application settings, loaded from environment variables / .env file."""
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "CodeMentor AI API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./codementor.db"
    CORS_ORIGINS: str = "http://localhost:5173"

    # Auth
    SECRET_KEY: str = "change-me-in-production-use-a-long-random-string"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ADMIN_EMAILS: str = ""

    # AI (Ollama, local OpenAI-compatible server)
    OLLAMA_BASE_URL: str = "http://localhost:11434/v1"
    OLLAMA_MODEL: str = "llama3.2:3b"
    OLLAMA_MAX_TOKENS: int = 8192
    OLLAMA_TIMEOUT_SECONDS: float = 120.0

    # Sandbox
    DOCKER_SANDBOX_IMAGE: str = "python:3.12-slim"   # Python image (kept for compatibility)
    DOCKER_IMAGE_JAVASCRIPT: str = "node:22-slim"
    DOCKER_IMAGE_C: str = "gcc:14"
    DOCKER_IMAGE_CPP: str = "gcc:14"
    DOCKER_IMAGE_JAVA: str = "eclipse-temurin:21-jdk"
    EXECUTION_TIMEOUT_SECONDS: int = 5
    COMPILE_TIMEOUT_SECONDS: int = 20
    SANDBOX_MEMORY_MB: int = 256
    SANDBOX_CPUS: float = 0.5
    SANDBOX_PIDS_LIMIT: int = 64
    SANDBOX_WORKDIR: str = ""  # host dir for temp workspaces; empty = system temp
    MAX_CODE_BYTES: int = 64_000
    MAX_STDIN_BYTES: int = 16_000
    MAX_OUTPUT_BYTES: int = 32_000
    MAX_REQUEST_BYTES: int = 1_048_576  # reject request bodies larger than 1 MiB

    # Rate limits (requests per minute, per user)
    RATE_LIMIT_AI_PER_MIN: int = 20
    RATE_LIMIT_EXEC_PER_MIN: int = 30

    @model_validator(mode="after")
    def _check_secret(self) -> "Settings":
        placeholders = {"", "change-me-in-production-use-a-long-random-string", "replace-with-a-long-random-secret"}
        if self.SECRET_KEY.strip() in placeholders and self.ENVIRONMENT == "production":
            raise ValueError(
                "SECRET_KEY must be changed from the default in production. "
                "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def admin_emails_list(self) -> list[str]:
        return [e.strip().lower() for e in self.ADMIN_EMAILS.split(",") if e.strip()]

    @property
    def ai_configured(self) -> bool:
        return bool(self.OLLAMA_BASE_URL and self.OLLAMA_MODEL)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()