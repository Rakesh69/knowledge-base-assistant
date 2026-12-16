from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbDep, PipelineDep, SessionFactoryDep
from app.core.errors import AppError
from app.rag.pipeline import SourcesEvent, TokenEvent
from app.schemas.rag import AskRequest, AskResponse, SearchResponse
from app.services import qa_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["rag"])


@router.get("/search", response_model=SearchResponse)
def search(
    _: CurrentUser,
    db: DbDep,
    pipeline: PipelineDep,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    category_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
) -> SearchResponse:
    """Semantic search: the most relevant passages, without generating an answer."""
    results = pipeline.search(db, q.strip(), category_id=category_id, top_k=limit)
    return SearchResponse(query=q.strip(), results=[qa_service.to_source_out(r) for r in results])


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, user: CurrentUser, db: DbDep, pipeline: PipelineDep) -> AskResponse:
    started = time.perf_counter()
    answer = pipeline.answer(db, body.question, category_id=body.category_id, top_k=body.top_k)
    latency_ms = round((time.perf_counter() - started) * 1000)
    query = qa_service.record_query(
        db,
        user=user,
        question=body.question,
        answer=answer.text,
        sources=answer.sources,
        category_id=body.category_id,
        latency_ms=latency_ms,
    )
    return AskResponse(
        query_id=query.id,
        answer=answer.text,
        sources=[qa_service.to_source_out(s) for s in answer.sources],
        latency_ms=latency_ms,
    )


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/ask/stream")
def ask_stream(
    body: AskRequest,
    user: CurrentUser,
    pipeline: PipelineDep,
    session_factory: SessionFactoryDep,
) -> StreamingResponse:
    """Server-sent events: `sources`, then many `token`s, then `done` (or `error`)."""
    user_id = user.id

    def events() -> Iterator[str]:
        started = time.perf_counter()
        parts: list[str] = []
        sources = []
        with session_factory() as db:
            try:
                for event in pipeline.stream_answer(
                    db, body.question, category_id=body.category_id, top_k=body.top_k
                ):
                    if isinstance(event, SourcesEvent):
                        sources = event.sources
                        yield _sse(
                            "sources", [qa_service.to_source_out(s).model_dump() for s in sources]
                        )
                    elif isinstance(event, TokenEvent):
                        parts.append(event.text)
                        yield _sse("token", {"text": event.text})
                latency_ms = round((time.perf_counter() - started) * 1000)
                db_user = db.get(type(user), user_id)
                query = qa_service.record_query(
                    db,
                    user=db_user,
                    question=body.question,
                    answer="".join(parts),
                    sources=sources,
                    category_id=body.category_id,
                    latency_ms=latency_ms,
                )
                yield _sse("done", {"query_id": query.id, "latency_ms": latency_ms})
            except AppError as exc:
                yield _sse("error", {"detail": exc.message})
            except Exception:
                logger.exception("Streaming answer failed")
                yield _sse("error", {"detail": "Something went wrong while answering."})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
