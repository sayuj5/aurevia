"""
Centralized app configuration.
Loads from environment variables / .env file so secrets never live in code.
"""
from functools import lru_cache
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_INSECURE_DEFAULT_SECRET = "insecure-dev-key-change-me"


class Settings(BaseSettings):
    # App
    app_name: str = "Aurevia"
    environment: str = "development"
    debug: bool = True

    # Database
    database_url: str = "sqlite:///./aurevia.db"

    # Optional Redis (for multi-worker WebSocket pub/sub)
    redis_url: str = ""

    # Auth
    secret_key: str = _INSECURE_DEFAULT_SECRET
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # External / Internal AI Service
    ai_service_url: str = ""
    ai_service_api_key: str = ""
    ai_inference_required: bool = False
    ai_api_key: str = ""
    ai_model: str = "claude-sonnet-4-6"
    ai_api_url: str = "https://api.anthropic.com/v1/messages"
    ai_request_timeout_seconds: int = 30

    # CORS - comma separated string, parsed into a list.
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    cors_origin_regex: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        # Normalize Render/Heroku-style postgres:// URLs for SQLAlchemy 2.0
        if self.database_url.startswith("postgres://"):
            self.database_url = self.database_url.replace("postgres://", "postgresql://", 1)

        if self.environment.lower() == "production":
            if self.secret_key == _INSECURE_DEFAULT_SECRET or len(self.secret_key) < 32:
                raise ValueError(
                    "In production, SECRET_KEY must be set to a secure random string of at least 32 characters."
                )
            if not self.cors_origin_list:
                raise ValueError("In production, CORS_ORIGINS must not be empty.")
            if "*" in self.cors_origin_list:
                raise ValueError("In production, CORS_ORIGINS must not contain wildcard '*'.")
            db_lower = self.database_url.lower()
            if db_lower.startswith("sqlite") or not (
                db_lower.startswith("postgresql://") or db_lower.startswith("postgresql+psycopg2://")
            ):
                raise ValueError(
                    "In production, DATABASE_URL must use PostgreSQL (postgresql:// or postgresql+psycopg2://), not SQLite."
                )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    # cached so we don't re-read env vars on every request
    return Settings()


settings = get_settings()
