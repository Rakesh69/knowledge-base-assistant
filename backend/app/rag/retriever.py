"""Vector retrieval from pgvector with metadata filtering."""

from __future__ import annotations

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Chunk, Document, DocumentStatus
from app.rag.types import RetrievedChunk


def retrieve(
    db: Session,
    query_embedding: list[float],
    *,
    limit: int,
    category_id: int | None = None,
    min_similarity: float = 0.0,
) -> list[RetrievedChunk]:
    """Return the `limit` nearest chunks (cosine) from documents that are ready.

    `category_id` filters by the owning document's category (metadata filtering).
    """
    distance = Chunk.embedding.cosine_distance(query_embedding).label("distance")
    statement = (
        select(Chunk, Document, distance)
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.status == DocumentStatus.READY)
        .order_by(distance)
        .limit(limit)
    )
    if category_id is not None:
        statement = statement.where(Document.category_id == category_id)

    # A wider HNSW search keeps recall high when the filter discards many candidates.
    db.execute(text("SET LOCAL hnsw.ef_search = 100"))

    results: list[RetrievedChunk] = []
    for chunk, document, dist in db.execute(statement):
        similarity = max(0.0, 1.0 - float(dist))
        if similarity < min_similarity:
            continue
        results.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=document.id,
                filename=document.filename,
                category=document.category.name if document.category else None,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                section=chunk.meta.get("section"),
                page=chunk.meta.get("page"),
                vector_score=similarity,
                score=similarity,
            )
        )
    return results
