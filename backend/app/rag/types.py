from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk returned by retrieval, with the metadata needed for citations."""

    chunk_id: int
    document_id: int
    filename: str
    category: str | None
    chunk_index: int
    content: str
    section: str | None
    page: int | None
    vector_score: float  # cosine similarity, 0..1
    score: float  # final score after reranking, 0..1


@dataclass(frozen=True)
class RagAnswer:
    text: str
    sources: list[RetrievedChunk]
