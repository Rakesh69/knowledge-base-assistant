from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class Totals(BaseModel):
    users: int
    documents: int
    documents_ready: int
    documents_processing: int
    documents_failed: int
    chunks: int
    categories: int
    queries: int
    queries_last_7_days: int
    unanswered_queries: int
    avg_latency_ms: int


class DailyCount(BaseModel):
    day: date
    count: int


class TopQuestion(BaseModel):
    question: str
    count: int


class CategoryUsage(BaseModel):
    category: str
    documents: int


class RecentQuery(BaseModel):
    id: int
    question: str
    user: str | None
    source_count: int
    latency_ms: int
    created_at: datetime


class FailedDocument(BaseModel):
    id: int
    filename: str
    error: str | None


class AdminStats(BaseModel):
    totals: Totals
    queries_per_day: list[DailyCount]
    top_questions: list[TopQuestion]
    documents_by_category: list[CategoryUsage]
    recent_queries: list[RecentQuery]
    failed_documents: list[FailedDocument]
