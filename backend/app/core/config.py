"""Application settings, loaded from environment variables or a `.env` file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
INSECURE_JWT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # `backend/.env` wins over the repo-level `.env` shared with docker-compose/frontend.
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Knowledge Base Assistant API"
    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5434/knowledge_base"

    jwt_secret: str = INSECURE_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60 * 8, gt=0)
    allow_registration: bool = True
    admin_email: str | None = None
    admin_password: str | None = None

    # demo = offline keyword embeddings/chat (dev only)
    llm_provider: Literal["openai", "gemini", "demo"] = "openai"
    embedding_provider: Literal["openai", "gemini", "local", "demo"] = "openai"
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    openai_chat_model: str = "gpt-4o-mini"
    gemini_chat_model: str = "gemini-2.0-flash"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_embedding_model: str = "gemini-embedding-001"
    local_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    # Keep in sync with chunks.embedding; changing this needs a migration + reindex.
    embedding_dimensions: int = Field(default=1536, ge=8, le=2000)
    llm_timeout_seconds: float = Field(default=60.0, gt=0)

    chunk_size: int = Field(default=1000, gt=0)
    chunk_overlap: int = Field(default=150, ge=0)
    retrieval_top_k: int = Field(default=5, ge=1, le=20)
    retrieval_fetch_k: int = Field(default=20, ge=1, le=100)
    min_similarity: float = Field(default=0.25, ge=0.0, le=1.0)
    rerank_enabled: bool = True
    rerank_vector_weight: float = Field(default=0.7, ge=0.0, le=1.0)

    upload_dir: Path = BACKEND_DIR / "storage" / "uploads"
    max_upload_mb: int = Field(default=20, ge=1, le=500)

    @field_validator("database_url")
    @classmethod
    def _use_psycopg3_driver(cls, value: str) -> str:
        """Accept plain `postgresql://` URLs (as used by most tools) and select psycopg 3."""
        for prefix in ("postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @model_validator(mode="after")
    def _validate(self) -> Settings:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        if self.retrieval_fetch_k < self.retrieval_top_k:
            raise ValueError("RETRIEVAL_FETCH_K must be >= RETRIEVAL_TOP_K")
        if self.environment == "production" and self.jwt_secret == INSECURE_JWT_SECRET:
            raise ValueError("JWT_SECRET must be set in production")
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()

