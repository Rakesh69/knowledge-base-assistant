"""RAG ask/search pipeline."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ConfigurationError, ProviderError
from app.rag.prompts import ANSWER_PROMPT, NO_ANSWER, format_context
from app.rag.reranker import Reranker
from app.rag.retriever import retrieve
from app.rag.types import RagAnswer, RetrievedChunk

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SourcesEvent:
    sources: list[RetrievedChunk]


@dataclass(frozen=True)
class TokenEvent:
    text: str


StreamEvent = SourcesEvent | TokenEvent


def _text(content: Any) -> str:
    """Chat models return a string or a list of content blocks; normalise to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block if isinstance(block, str) else str(block.get("text", ""))
            for block in content
            if isinstance(block, (str, dict))
        )
    return ""


class RagPipeline:
    def __init__(
        self,
        embeddings: Embeddings,
        llm: BaseChatModel,
        reranker: Reranker,
        settings: Settings,
    ) -> None:
        self._embeddings = embeddings
        self._llm = llm
        self._reranker = reranker
        self._settings = settings

    # -- retrieval ---------------------------------------------------------------------------
    def embed_query(self, question: str) -> list[float]:
        try:
            vector = self._embeddings.embed_query(question)
        except AppError:
            raise
        except Exception as exc:
            logger.exception("Embedding request failed")
            raise ProviderError(f"Embedding request failed: {exc}") from exc
        if len(vector) != self._settings.embedding_dimensions:
            raise ConfigurationError(
                f"The embedding model returned {len(vector)} dimensions but "
                f"EMBEDDING_DIMENSIONS is {self._settings.embedding_dimensions}."
            )
        return vector

    def search(
        self,
        db: Session,
        question: str,
        *,
        category_id: int | None = None,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        top_k = top_k or self._settings.retrieval_top_k
        candidates = retrieve(
            db,
            self.embed_query(question),
            limit=max(self._settings.retrieval_fetch_k, top_k),
            category_id=category_id,
            min_similarity=self._settings.min_similarity,
        )
        if self._settings.rerank_enabled:
            candidates = self._reranker.rerank(question, candidates)
        return candidates[:top_k]

    # -- generation --------------------------------------------------------------------------
    def _messages(self, question: str, sources: list[RetrievedChunk]) -> Any:
        return ANSWER_PROMPT.format_messages(question=question, context=format_context(sources))

    def answer(
        self,
        db: Session,
        question: str,
        *,
        category_id: int | None = None,
        top_k: int | None = None,
    ) -> RagAnswer:
        sources = self.search(db, question, category_id=category_id, top_k=top_k)
        if not sources:
            return RagAnswer(text=NO_ANSWER, sources=[])
        try:
            reply = self._llm.invoke(self._messages(question, sources))
        except AppError:
            raise
        except Exception as exc:
            logger.exception("LLM request failed")
            raise ProviderError(f"The language model request failed: {exc}") from exc
        return RagAnswer(text=_text(reply.content).strip(), sources=sources)

    def stream_answer(
        self,
        db: Session,
        question: str,
        *,
        category_id: int | None = None,
        top_k: int | None = None,
    ) -> Iterator[StreamEvent]:
        """Yield the sources first, then the answer text token by token."""
        sources = self.search(db, question, category_id=category_id, top_k=top_k)
        yield SourcesEvent(sources)
        if not sources:
            yield TokenEvent(NO_ANSWER)
            return
        try:
            for chunk in self._llm.stream(self._messages(question, sources)):
                if token := _text(chunk.content):
                    yield TokenEvent(token)
        except AppError:
            raise
        except Exception as exc:
            logger.exception("LLM stream failed")
            raise ProviderError(f"The language model request failed: {exc}") from exc
