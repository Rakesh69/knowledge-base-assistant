"""Embedding and chat model wiring."""

from __future__ import annotations

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from app.core.config import Settings
from app.core.errors import ConfigurationError


def _require(value: str | None, env_name: str) -> str:
    if not value:
        raise ConfigurationError(f"{env_name} is not configured on the server.")
    return value


def build_embeddings(settings: Settings) -> Embeddings:
    """Create the embedding model. Output size is forced to `EMBEDDING_DIMENSIONS`."""
    provider = settings.embedding_provider
    if provider == "demo":
        from app.rag.demo import HashingEmbeddings

        return HashingEmbeddings(settings.embedding_dimensions)
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        model = settings.openai_embedding_model
        extra = {"dimensions": settings.embedding_dimensions} if "embedding-3" in model else {}
        return OpenAIEmbeddings(
            model=model,
            api_key=_require(settings.openai_api_key, "OPENAI_API_KEY"),  # type: ignore[arg-type]
            timeout=settings.llm_timeout_seconds,
            **extra,
        )
    if provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=settings.gemini_embedding_model,
            google_api_key=_require(settings.gemini_api_key, "GEMINI_API_KEY"),
            output_dimensionality=settings.embedding_dimensions,
        )
    # provider == "local": sentence-transformers, installed separately (see README).
    try:
        from langchain_huggingface import HuggingFaceEmbeddings
    except ImportError as exc:
        raise ConfigurationError(
            "EMBEDDING_PROVIDER=local needs `pip install langchain-huggingface "
            "sentence-transformers`."
        ) from exc
    return HuggingFaceEmbeddings(
        model_name=settings.local_embedding_model,
        encode_kwargs={"normalize_embeddings": True},
    )


def build_chat_model(settings: Settings) -> BaseChatModel:
    """Create the chat model used to write answers (deterministic, temperature 0)."""
    if settings.llm_provider == "demo":
        from app.rag.demo import ExtractiveChatModel

        return ExtractiveChatModel()
    if settings.llm_provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.openai_chat_model,
            api_key=_require(settings.openai_api_key, "OPENAI_API_KEY"),  # type: ignore[arg-type]
            temperature=0,
            timeout=settings.llm_timeout_seconds,
        )
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=settings.gemini_chat_model,
        google_api_key=_require(settings.gemini_api_key, "GEMINI_API_KEY"),
        temperature=0,
    )
