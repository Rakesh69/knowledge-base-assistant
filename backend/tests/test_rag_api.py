from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_pipeline
from app.core.config import get_settings
from app.core.errors import ConfigurationError
from app.main import create_app
from app.models import Query
from app.rag.demo import HashingEmbeddings
from app.rag.pipeline import RagPipeline
from app.rag.prompts import NO_ANSWER
from app.rag.reranker import HybridReranker
from tests.conftest import upload
from tests.helpers import LEAVE_POLICY, REMOTE_POLICY


@pytest.fixture
def indexed(client: TestClient, admin_headers) -> dict[str, int]:
    """Two documents in two categories; returns the category ids by name."""
    ids = {}
    for name, filename, content in (
        ("HR", "leave.md", LEAVE_POLICY),
        ("IT", "remote.md", REMOTE_POLICY),
    ):
        ids[name] = client.post(
            "/api/categories", headers=admin_headers, json={"name": name}
        ).json()["id"]
        assert upload(client, admin_headers, filename, content, ids[name]).status_code == 202
    return ids


def test_ask_returns_a_cited_answer(client: TestClient, indexed, employee_headers) -> None:
    response = client.post(
        "/api/ask", headers=employee_headers, json={"question": "How many days of annual leave?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert "24 days" in body["answer"]
    top = body["sources"][0]
    assert top["filename"] == "leave.md"
    assert top["category"] == "HR"
    assert top["section"] == "Leave Policy > Annual Leave"
    assert 0 < top["score"] <= 1
    assert body["latency_ms"] >= 0


def test_ask_is_filtered_by_category(client: TestClient, indexed, employee_headers) -> None:
    question = {"question": "How many days of annual leave?", "category_id": indexed["IT"]}
    sources = client.post("/api/ask", headers=employee_headers, json=question).json()["sources"]
    assert {s["filename"] for s in sources} <= {"remote.md"}


def test_ask_without_relevant_documents(client: TestClient, indexed, employee_headers) -> None:
    body = client.post(
        "/api/ask", headers=employee_headers, json={"question": "zebra xylophone quasar"}
    ).json()
    assert body["answer"] == NO_ANSWER
    assert body["sources"] == []


def test_ask_on_an_empty_knowledge_base(client: TestClient, employee_headers) -> None:
    body = client.post("/api/ask", headers=employee_headers, json={"question": "Anything?"}).json()
    assert body["answer"] == NO_ANSWER


def test_documents_still_processing_are_not_searched(
    client: TestClient, indexed, employee_headers, db: Session
) -> None:
    from app.models import Document

    for document in db.scalars(select(Document)):
        document.status = "processing"
    db.commit()
    body = client.post(
        "/api/ask", headers=employee_headers, json={"question": "annual leave"}
    ).json()
    assert body["sources"] == []


def test_ask_requires_login_and_valid_input(client: TestClient, employee_headers) -> None:
    assert client.post("/api/ask", json={"question": "hi"}).status_code == 401
    assert (
        client.post("/api/ask", headers=employee_headers, json={"question": "  "}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/ask", headers=employee_headers, json={"question": "x", "top_k": 99}
        ).status_code
        == 422
    )


def test_questions_are_recorded(client: TestClient, indexed, employee, db: Session) -> None:
    user, headers = employee
    client.post("/api/ask", headers=headers, json={"question": "How many days of annual leave?"})
    query = db.scalars(select(Query)).one()
    assert query.user_id == user.id
    assert query.sources[0]["filename"] == "leave.md"
    assert "24 days" in query.answer


def test_semantic_search(client: TestClient, indexed, employee_headers) -> None:
    response = client.get(
        "/api/search", headers=employee_headers, params={"q": "corporate VPN security"}
    )
    assert response.status_code == 200
    results = response.json()["results"]
    assert results[0]["filename"] == "remote.md"
    assert results[0]["score"] >= results[-1]["score"]

    filtered = client.get(
        "/api/search",
        headers=employee_headers,
        params={"q": "corporate VPN security", "category_id": indexed["HR"], "limit": 3},
    ).json()["results"]
    assert all(r["filename"] == "leave.md" for r in filtered)
    assert client.get("/api/search", headers=employee_headers, params={"q": ""}).status_code == 422


def _parse_sse(raw: str) -> list[tuple[str, dict | list]]:
    events = []
    for block in raw.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_streaming_answer(client: TestClient, indexed, employee, db: Session) -> None:
    _, headers = employee
    response = client.post(
        "/api/ask/stream", headers=headers, json={"question": "How many days of annual leave?"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse(response.text)
    kinds = [kind for kind, _ in events]
    assert kinds[0] == "sources"
    assert kinds[-1] == "done"
    assert kinds.count("token") > 3
    text = "".join(data["text"] for kind, data in events if kind == "token")
    assert "24 days" in text

    query = db.scalars(select(Query)).one()
    assert query.answer == text
    assert events[-1][1]["query_id"] == query.id


def test_streaming_requires_login(client: TestClient) -> None:
    assert client.post("/api/ask/stream", json={"question": "hi"}).status_code == 401


def _client_with_llm(reply: AIMessage | Exception) -> TestClient:
    class Boom(GenericFakeChatModel):
        def _generate(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            raise RuntimeError("provider is down")

        def _stream(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            raise RuntimeError("provider is down")

    settings = get_settings()
    llm = (
        Boom(messages=iter([]))
        if isinstance(reply, Exception)
        else GenericFakeChatModel(messages=iter([reply]))
    )
    pipeline = RagPipeline(
        HashingEmbeddings(settings.embedding_dimensions), llm, HybridReranker(), settings
    )
    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: pipeline
    return TestClient(app)


def test_llm_failure_is_a_502(indexed, employee_headers) -> None:
    with _client_with_llm(RuntimeError()) as client:
        response = client.post(
            "/api/ask", headers=employee_headers, json={"question": "annual leave days?"}
        )
    assert response.status_code == 502
    assert "provider is down" in response.json()["detail"]


def test_llm_failure_while_streaming_is_reported_as_an_event(indexed, employee_headers) -> None:
    with _client_with_llm(RuntimeError()) as client:
        response = client.post(
            "/api/ask/stream", headers=employee_headers, json={"question": "annual leave days?"}
        )
    events = _parse_sse(response.text)
    assert events[-1][0] == "error"
    assert "provider is down" in events[-1][1]["detail"]


def test_missing_provider_configuration_is_a_503(employee_headers) -> None:
    def not_configured() -> RagPipeline:
        raise ConfigurationError("OPENAI_API_KEY is not configured on the server.")

    app = create_app()
    app.dependency_overrides[get_pipeline] = not_configured
    with TestClient(app) as client:
        response = client.post("/api/ask", headers=employee_headers, json={"question": "hello?"})
    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["detail"]


def test_a_real_llm_answer_is_passed_through(indexed, employee_headers) -> None:
    with _client_with_llm(AIMessage(content="You get 24 days [1].")) as client:
        body = client.post(
            "/api/ask", headers=employee_headers, json={"question": "How many annual leave days?"}
        ).json()
    assert body["answer"] == "You get 24 days [1]."
    assert body["sources"]
