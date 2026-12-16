"""Background ingestion: load -> chunk -> embed -> store."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from langchain_core.embeddings import Embeddings
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, DocumentLoadError, ProviderError
from app.models import Chunk, Document, DocumentStatus
from app.rag.chunking import split_documents
from app.rag.loaders import load_documents

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 64


class IngestionService:
    """Indexes one document at a time in its own database session.

    It runs after the HTTP response (FastAPI background task), so it cannot share the
    request's session. `embeddings_factory` is called lazily so a missing API key is
    recorded on the document instead of breaking the upload request.
    """

    def __init__(
        self,
        session_factory: Callable[[], Session],
        embeddings_factory: Callable[[], Embeddings],
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._embeddings_factory = embeddings_factory
        self._settings = settings

    def _embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._embeddings_factory()
        vectors: list[list[float]] = []
        try:
            for start in range(0, len(texts), EMBED_BATCH_SIZE):
                vectors.extend(embeddings.embed_documents(texts[start : start + EMBED_BATCH_SIZE]))
        except AppError:
            raise
        except Exception as exc:
            logger.exception("Embedding request failed")
            raise ProviderError(f"Embedding request failed: {exc}") from exc
        expected = self._settings.embedding_dimensions
        if vectors and len(vectors[0]) != expected:
            raise ProviderError(
                f"The embedding model returned {len(vectors[0])} dimensions but "
                f"EMBEDDING_DIMENSIONS is {expected}."
            )
        return vectors

    def ingest(self, document_id: int) -> None:
        with self._session_factory() as db:
            document = db.get(Document, document_id)
            if document is None:
                return
            try:
                self._index(db, document)
            except Exception as exc:
                db.rollback()
                if not isinstance(exc, AppError):
                    logger.exception("Unexpected error while indexing document %s", document_id)
                message = exc.message if isinstance(exc, AppError) else "Unexpected indexing error."
                self._mark_failed(db, document_id, message)

    def _index(self, db: Session, document: Document) -> None:
        loaded = load_documents(Path(document.storage_path), document.file_type)
        pieces = split_documents(
            loaded,
            file_type=document.file_type,
            chunk_size=self._settings.chunk_size,
            chunk_overlap=self._settings.chunk_overlap,
        )
        if not pieces:
            raise DocumentLoadError("No text could be extracted.")

        vectors = self._embed([piece.page_content for piece in pieces])

        category = document.category.name if document.category else None
        db.execute(delete(Chunk).where(Chunk.document_id == document.id))
        for index, (piece, vector) in enumerate(zip(pieces, vectors, strict=True)):
            metadata = {
                "filename": document.filename,
                "file_type": document.file_type,
                "category": category,
                **{k: v for k, v in piece.metadata.items() if k in ("section", "page")},
            }
            db.add(
                Chunk(
                    document_id=document.id,
                    chunk_index=index,
                    content=piece.page_content,
                    meta=metadata,
                    embedding=vector,
                )
            )
        document.status = DocumentStatus.READY
        document.chunk_count = len(pieces)
        document.error = None
        db.commit()
        logger.info("Indexed document %s (%s chunks)", document.id, len(pieces))

    @staticmethod
    def _mark_failed(db: Session, document_id: int, message: str) -> None:
        document = db.get(Document, document_id)
        if document is None:
            return
        document.status = DocumentStatus.FAILED
        document.error = message[:1000]
        document.chunk_count = 0
        db.commit()
