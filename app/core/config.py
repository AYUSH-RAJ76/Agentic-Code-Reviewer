from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"

    llm_provider: str = "groq"

    groq_api_key: str
    groq_model: str = "openai/gpt-oss-120b"

    github_token: str | None = None
    github_test_owner: str | None = None
    github_test_repo: str | None = None
    github_test_pr_number: int | None = None

    github_webhook_secret: str | None = None

    database_url: str = "sqlite:///./review_agent.db"

    review_retention_days: int = Field(
        default=90,
        gt=0,
    )

    memory_retention_days: int = Field(
        default=180,
        gt=0,
    )

    memory_min_confidence: float = Field(
        default=0.70,
        ge=0.0,
        le=1.0,
    )
    cors_origins: list[str] = Field(
        default=["http://localhost:5173"],
    )

    allowed_hosts: list[str] = Field(
        default=[
            "localhost",
            "127.0.0.1",
        ],
    )

    # Production controls.  These defaults keep local development usable while
    # making all operational limits explicit and configurable.
    worker_concurrency: int = Field(default=1, gt=0, le=32)
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    job_timeout_seconds: int = Field(default=1800, gt=0)
    job_queue_poll_seconds: float = Field(default=1.0, gt=0)
    rate_limit_requests: int = Field(default=60, gt=0)
    rate_limit_window_seconds: int = Field(default=60, gt=0)
    log_format: str = "text"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        allowed = {
            "development",
            "testing",
            "production",
        }

        if value not in allowed:
            raise ValueError(
                f"app_env must be one of: {', '.join(sorted(allowed))}"
            )

        return value

    @field_validator("log_format")
    @classmethod
    def validate_log_format(cls, value: str) -> str:
        if value not in {"text", "json"}:
            raise ValueError("log_format must be 'text' or 'json'")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
