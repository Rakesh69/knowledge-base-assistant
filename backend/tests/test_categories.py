from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import upload
from tests.helpers import LEAVE_POLICY


def test_admin_manages_categories(client: TestClient, admin_headers) -> None:
    created = client.post(
        "/api/categories", headers=admin_headers, json={"name": " HR ", "description": "People"}
    )
    assert created.status_code == 201
    assert created.json()["name"] == "HR"
    category_id = created.json()["id"]

    assert (
        client.post("/api/categories", headers=admin_headers, json={"name": "HR"}).status_code
        == 409
    )

    renamed = client.patch(
        f"/api/categories/{category_id}", headers=admin_headers, json={"name": "People Ops"}
    )
    assert renamed.json()["name"] == "People Ops"
    assert renamed.json()["description"] == "People"

    assert client.delete(f"/api/categories/{category_id}", headers=admin_headers).status_code == 204
    assert client.get("/api/categories", headers=admin_headers).json() == []
    assert client.delete(f"/api/categories/{category_id}", headers=admin_headers).status_code == 404


def test_employees_can_list_but_not_change_categories(
    client: TestClient, admin_headers, employee_headers
) -> None:
    client.post("/api/categories", headers=admin_headers, json={"name": "IT"})
    assert len(client.get("/api/categories", headers=employee_headers).json()) == 1
    assert (
        client.post("/api/categories", headers=employee_headers, json={"name": "X"}).status_code
        == 403
    )
    assert (
        client.patch("/api/categories/1", headers=employee_headers, json={"name": "X"}).status_code
        == 403
    )
    assert client.delete("/api/categories/1", headers=employee_headers).status_code == 403


def test_list_includes_document_counts_and_deleting_keeps_documents(
    client: TestClient, admin_headers
) -> None:
    category = client.post("/api/categories", headers=admin_headers, json={"name": "HR"}).json()
    upload(client, admin_headers, "leave.md", LEAVE_POLICY, category["id"])
    assert client.get("/api/categories", headers=admin_headers).json()[0]["document_count"] == 1

    client.delete(f"/api/categories/{category['id']}", headers=admin_headers)
    documents = client.get("/api/documents", headers=admin_headers).json()
    assert documents["total"] == 1
    assert documents["items"][0]["category"] is None
