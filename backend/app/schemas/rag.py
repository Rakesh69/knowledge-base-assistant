from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SourceOut(BaseModel):
    chunk_id: int
    document_id: int
    filename: str
    category: str | None
    chunk_index: int
    section: str | None
    page: int | None
    score: float
    text: str


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)
    category_id: int | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class AskResponse(BaseModel):
    query_id: int
    answer: str
    sources: list[SourceOut]
    latency_ms: int


class SearchResponse(BaseModel):
    query: str
    results: list[SourceOut]
