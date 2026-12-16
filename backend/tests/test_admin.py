from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from tests.conftest import upload
from tests.helpers import LEAVE_POLICY


def test_stats_are_admin_only(client: TestClient, employee_headers) -> None:
    assert client.get("/api/admin/stats").status_code == 401
    assert client.get("/api/admin/stats", headers=employee_headers).status_code == 403


def test_empty_stats(client: TestClient, admin_headers) -> None:
    stats = client.get("/api/admin/stats", headers=admin_headers).json()
    assert stats["totals"]["documents"] == 0
    assert stats["totals"]["queries"] == 0
    assert stats["top_questions"] == []
    assert len(stats["queries_per_day"]) == 14
    assert sum(d["count"] for d in stats["queries_per_day"]) == 0


def test_stats_reflect_activity(client: TestClient, admin_headers, employee_headers) -> None:
    category = client.post("/api/categories", headers=admin_headers, json={"name": "HR"}).json()[
        "id"
    ]
    upload(client, admin_headers, "leave.md", LEAVE_POLICY, category)
    upload(client, admin_headers, "broken.pdf", b"not a pdf")
    for question in ("How many annual leave days?", "how many annual leave days? ", "zebra quasar"):
        client.post("/api/ask", headers=employee_headers, json={"question": question})

    stats = client.get("/api/admin/stats", headers=admin_headers).json()
    totals = stats["totals"]
    assert totals["users"] == 2
    assert (totals["documents"], totals["documents_ready"], totals["documents_failed"]) == (2, 1, 1)
    assert totals["chunks"] >= 2
    assert totals["categories"] == 1
    assert totals["queries"] == 3
    assert totals["queries_last_7_days"] == 3
    assert totals["unanswered_queries"] == 1

    assert stats["top_questions"][0] == {"question": "how many annual leave days?", "count": 2}
    assert (
        stats["queries_per_day"][-1] == {"day": date.today().isoformat(), "count": 3}
        or sum(d["count"] for d in stats["queries_per_day"]) == 3
    )
    assert {c["category"]: c["documents"] for c in stats["documents_by_category"]} == {
        "HR": 1,
        "Uncategorised": 1,
    }
    assert stats["failed_documents"][0]["filename"] == "broken.pdf"
    assert stats["recent_queries"][0]["user"] == "employee@example.com"
