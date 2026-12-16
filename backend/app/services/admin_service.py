from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Chunk, Document, DocumentStatus, Query, User
from app.schemas.admin import (
    AdminStats,
    CategoryUsage,
    DailyCount,
    FailedDocument,
    RecentQuery,
    TopQuestion,
    Totals,
)

DAYS = 14


def _count(db: Session, column: object, *where: object) -> int:
    return db.scalar(select(func.count(column)).where(*where)) or 0  # type: ignore[call-overload]


def get_stats(db: Session) -> AdminStats:
    now = datetime.now(UTC)
    week_ago = now - timedelta(days=7)

    by_status = dict(
        db.execute(select(Document.status, func.count()).group_by(Document.status)).all()
    )
    avg_latency = db.scalar(select(func.avg(Query.latency_ms))) or 0
    totals = Totals(
        users=_count(db, User.id),
        documents=sum(by_status.values()),
        documents_ready=by_status.get(DocumentStatus.READY, 0),
        documents_processing=by_status.get(DocumentStatus.PROCESSING, 0),
        documents_failed=by_status.get(DocumentStatus.FAILED, 0),
        chunks=_count(db, Chunk.id),
        categories=_count(db, Category.id),
        queries=_count(db, Query.id),
        queries_last_7_days=_count(db, Query.id, Query.created_at >= week_ago),
        unanswered_queries=_count(db, Query.id, func.jsonb_array_length(Query.sources) == 0),
        avg_latency_ms=round(float(avg_latency)),
    )

    # Queries per day for the last DAYS days (days without queries are reported as 0).
    start = (now - timedelta(days=DAYS - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    day = func.date_trunc("day", func.timezone("UTC", Query.created_at)).label("day")
    counts = {
        row.day.date(): row.n
        for row in db.execute(
            select(day, func.count().label("n")).where(Query.created_at >= start).group_by(day)
        )
    }
    per_day = [
        DailyCount(
            day=(start + timedelta(days=i)).date(),
            count=counts.get((start + timedelta(days=i)).date(), 0),
        )
        for i in range(DAYS)
    ]

    normalized = func.lower(func.trim(Query.question))
    top_questions = [
        TopQuestion(question=question, count=n)
        for question, n in db.execute(
            select(normalized, func.count().label("n"))
            .group_by(normalized)
            .order_by(func.count().desc(), normalized)
            .limit(10)
        )
    ]

    by_category = [
        CategoryUsage(category=name or "Uncategorised", documents=n)
        for name, n in db.execute(
            select(Category.name, func.count(Document.id))
            .select_from(Document)
            .outerjoin(Category, Category.id == Document.category_id)
            .group_by(Category.name)
            .order_by(func.count(Document.id).desc())
        )
    ]

    recent = [
        RecentQuery(
            id=q.id,
            question=q.question,
            user=email,
            source_count=len(q.sources),
            latency_ms=q.latency_ms,
            created_at=q.created_at,
        )
        for q, email in db.execute(
            select(Query, User.email)
            .outerjoin(User, User.id == Query.user_id)
            .order_by(Query.created_at.desc(), Query.id.desc())
            .limit(10)
        )
    ]

    failed = [
        FailedDocument(id=d.id, filename=d.filename, error=d.error)
        for d in db.scalars(
            select(Document).where(Document.status == DocumentStatus.FAILED).limit(10)
        ).unique()
    ]

    return AdminStats(
        totals=totals,
        queries_per_day=per_day,
        top_questions=top_questions,
        documents_by_category=by_category,
        recent_queries=recent,
        failed_documents=failed,
    )
