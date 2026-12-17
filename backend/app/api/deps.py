"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langchain_core.embeddings import Embeddings
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import SessionLocal, get_db
from app.core.errors import AuthenticationError, PermissionDenied
from app.core.security import decode_access_token
from app.models import Role, User
from app.rag.pipeline import RagPipeline
from app.rag.providers import build_chat_model, build_embeddings
from app.rag.reranker import HybridReranker, NoopReranker
from app.services.ingestion_service import IngestionService

_bearer = HTTPBearer(auto_error=False)

SettingsDep = Annotated[Settings, Depends(get_settings)]
DbDep = Annotated[Session, Depends(get_db)]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: DbDep,
    settings: SettingsDep,
) -> User:
    if credentials is None:
        raise AuthenticationError("Not authenticated.")
    claims = decode_access_token(credentials.credentials, settings)
    try:
        user_id = int(claims["sub"])
    except (KeyError, ValueError):
        raise AuthenticationError("Invalid authentication token.") from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("This account is no longer available.")
    return user


def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != Role.ADMIN:
        raise PermissionDenied("Administrator access required.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_admin)]


@lru_cache
def get_embeddings() -> Embeddings:
    return build_embeddings(get_settings())


@lru_cache
def get_pipeline() -> RagPipeline:
    settings = get_settings()
    reranker = (
        HybridReranker(settings.rerank_vector_weight) if settings.rerank_enabled else NoopReranker()
    )
    return RagPipeline(get_embeddings(), build_chat_model(settings), reranker, settings)


def get_ingestion_service() -> IngestionService:
    return IngestionService(SessionLocal, get_embeddings, get_settings())


def get_session_factory() -> Callable[[], Session]:
    # Streaming responses outlive the request-scoped session.
    return SessionLocal


PipelineDep = Annotated[RagPipeline, Depends(get_pipeline)]
IngestionDep = Annotated[IngestionService, Depends(get_ingestion_service)]
SessionFactoryDep = Annotated[Callable[[], Session], Depends(get_session_factory)]

