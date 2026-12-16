from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Query, User
from app.rag.types import RetrievedChunk
from app.schemas.rag import SourceOut


def to_source_out(chunk: RetrievedChunk) -> SourceOut:
    return SourceOut(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        filename=chunk.filename,
        category=chunk.category,
        chunk_index=chunk.chunk_index,
        section=chunk.section,
        page=chunk.page,
        score=round(chunk.score, 4),
        text=chunk.content,
    )


def record_query(
    db: Session,
    *,
    user: User | None,
    question: str,
    answer: str,
    sources: list[RetrievedChunk],
    category_id: int | None,
    latency_ms: int,
) -> Query:
    """Persist a question for the admin dashboard (sources are stored without their text)."""
    query = Query(
        user_id=user.id if user else None,
        category_id=category_id,
        question=question,
        answer=answer,
        sources=[
            {
                "document_id": s.document_id,
                "filename": s.filename,
                "chunk_index": s.chunk_index,
                "score": round(s.score, 4),
                "section": s.section,
                "page": s.page,
            }
            for s in sources
        ],
        latency_ms=latency_ms,
    )
    db.add(query)
    db.commit()
    return query
