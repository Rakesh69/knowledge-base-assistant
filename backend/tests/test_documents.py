from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chunk
from tests.conftest import upload
from tests.helpers import LEAVE_POLICY, REMOTE_POLICY, make_docx, make_pdf


def _make_category(client: TestClient, headers, name: str) -> int:
    return client.post("/api/categories", headers=headers, json={"name": name}).json()["id"]


def test_upload_indexes_in_the_background(client: TestClient, admin_headers, db: Session) -> None:
    response = upload(client, admin_headers, "leave.md", LEAVE_POLICY)
    assert response.status_code == 202
    document_id = response.json()["id"]

    document = client.get(f"/api/documents/{document_id}", headers=admin_headers).json()
    assert document["status"] == "ready"
    assert document["chunk_count"] >= 2
    assert document["file_type"] == "md"

    chunks = db.scalars(select(Chunk).where(Chunk.document_id == document_id)).all()
    assert len(chunks) == document["chunk_count"]
    assert chunks[0].meta["filename"] == "leave.md"
    assert {c.meta.get("section") for c in chunks} >= {"Leave Policy > Annual Leave"}


def test_all_supported_formats_are_indexed(client: TestClient, admin_headers) -> None:
    files = {
        "a.pdf": make_pdf(["PDF text about expenses"]),
        "b.docx": make_docx(["Word text about onboarding"]),
        "c.txt": b"Plain text about holidays",
        "d.md": b"# Markdown\nText about benefits",
    }
    for name, content in files.items():
        response = upload(client, admin_headers, name, content)
        assert response.status_code == 202, name
        assert (
            client.get(f"/api/documents/{response.json()['id']}", headers=admin_headers).json()[
                "status"
            ]
            == "ready"
        ), name


def test_unreadable_file_is_marked_failed_with_a_reason(client: TestClient, admin_headers) -> None:
    response = upload(client, admin_headers, "broken.pdf", b"definitely not a pdf")
    document = client.get(f"/api/documents/{response.json()['id']}", headers=admin_headers).json()
    assert document["status"] == "failed"
    assert document["error"]


def test_upload_validation(client: TestClient, admin_headers) -> None:
    assert upload(client, admin_headers, "virus.exe", b"MZ").status_code == 415
    assert upload(client, admin_headers, "empty.txt", b"").status_code == 422
    assert upload(client, admin_headers, "big.txt", b"a" * (1024 * 1024 + 1)).status_code == 413
    assert upload(client, admin_headers, "x.md", b"text", category_id=999).status_code == 404


def test_only_admins_can_change_documents(
    client: TestClient, admin_headers, employee_headers
) -> None:
    assert upload(client, employee_headers, "leave.md", LEAVE_POLICY).status_code == 403
    document_id = upload(client, admin_headers, "leave.md", LEAVE_POLICY).json()["id"]

    assert client.get("/api/documents", headers=employee_headers).status_code == 200
    assert client.get(f"/api/documents/{document_id}", headers=employee_headers).status_code == 200
    assert (
        client.patch(f"/api/documents/{document_id}", headers=employee_headers, json={}).status_code
        == 403
    )
    assert (
        client.delete(f"/api/documents/{document_id}", headers=employee_headers).status_code == 403
    )
    assert (
        client.post(f"/api/documents/{document_id}/reindex", headers=employee_headers).status_code
        == 403
    )


def test_filename_cannot_escape_the_upload_dir(client: TestClient, admin_headers) -> None:
    response = upload(client, admin_headers, "../../etc/passwd.txt", b"harmless text content")
    assert response.json()["filename"] == "passwd.txt"


def test_list_filters_and_pagination(client: TestClient, admin_headers) -> None:
    hr = _make_category(client, admin_headers, "HR")
    it = _make_category(client, admin_headers, "IT")
    upload(client, admin_headers, "leave.md", LEAVE_POLICY, hr)
    upload(client, admin_headers, "remote.md", REMOTE_POLICY, it)
    upload(client, admin_headers, "broken.pdf", b"nope", it)

    def names(**params) -> list[str]:
        body = client.get("/api/documents", headers=admin_headers, params=params).json()
        return [d["filename"] for d in body["items"]]

    assert sorted(names()) == ["broken.pdf", "leave.md", "remote.md"]
    assert names(category_id=hr) == ["leave.md"]
    assert names(status="failed") == ["broken.pdf"]
    assert names(q="REMOTE") == ["remote.md"]
    assert names(q="%") == []  # LIKE wildcards are escaped
    page = client.get(
        "/api/documents", headers=admin_headers, params={"limit": 2, "offset": 2}
    ).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1


def test_changing_category_updates_chunk_metadata(
    client: TestClient, admin_headers, db: Session
) -> None:
    hr = _make_category(client, admin_headers, "HR")
    legal = _make_category(client, admin_headers, "Legal")
    document_id = upload(client, admin_headers, "leave.md", LEAVE_POLICY, hr).json()["id"]

    response = client.patch(
        f"/api/documents/{document_id}", headers=admin_headers, json={"category_id": legal}
    )
    assert response.json()["category"]["name"] == "Legal"
    categories = {c.meta["category"] for c in db.scalars(select(Chunk)).all()}
    assert categories == {"Legal"}

    cleared = client.patch(
        f"/api/documents/{document_id}", headers=admin_headers, json={"category_id": None}
    )
    assert cleared.json()["category"] is None

    renamed = client.patch(
        f"/api/documents/{document_id}", headers=admin_headers, json={"filename": "policy.md"}
    )
    assert renamed.json()["filename"] == "policy.md"
    bad_ext = client.patch(
        f"/api/documents/{document_id}", headers=admin_headers, json={"filename": "policy.pdf"}
    )
    assert bad_ext.status_code == 422


def test_delete_removes_chunks_and_file(client: TestClient, admin_headers, db: Session) -> None:
    document_id = upload(client, admin_headers, "leave.md", LEAVE_POLICY).json()["id"]
    from app.models import Document

    path = Path(db.get(Document, document_id).storage_path)
    assert path.exists()

    assert client.delete(f"/api/documents/{document_id}", headers=admin_headers).status_code == 204
    assert not path.exists()
    assert db.scalars(select(Chunk)).all() == []
    assert client.get(f"/api/documents/{document_id}", headers=admin_headers).status_code == 404


def test_reindex_rebuilds_chunks(client: TestClient, admin_headers, db: Session) -> None:
    document_id = upload(client, admin_headers, "leave.md", LEAVE_POLICY).json()["id"]
    before = [c.id for c in db.scalars(select(Chunk).order_by(Chunk.id)).all()]

    response = client.post(f"/api/documents/{document_id}/reindex", headers=admin_headers)
    assert response.status_code == 202
    document = client.get(f"/api/documents/{document_id}", headers=admin_headers).json()
    assert document["status"] == "ready"
    after = [c.id for c in db.scalars(select(Chunk).order_by(Chunk.id)).all()]
    assert len(after) == len(before)
    assert set(after).isdisjoint(before)  # old chunks were replaced, not duplicated


def test_reindex_recovers_a_failed_document(client: TestClient, admin_headers, db: Session) -> None:
    from app.models import Document

    document_id = upload(client, admin_headers, "notes.txt", b"Some real content to index.").json()[
        "id"
    ]
    document = db.get(Document, document_id)
    document.status = "failed"  # simulate a transient provider failure
    db.commit()
    db.expire_all()

    client.post(f"/api/documents/{document_id}/reindex", headers=admin_headers)
    assert (
        client.get(f"/api/documents/{document_id}", headers=admin_headers).json()["status"]
        == "ready"
    )


def test_reindex_needs_the_original_file(client: TestClient, admin_headers, db: Session) -> None:
    from app.models import Document

    document_id = upload(client, admin_headers, "leave.md", LEAVE_POLICY).json()["id"]
    Path(db.get(Document, document_id).storage_path).unlink()
    assert (
        client.post(f"/api/documents/{document_id}/reindex", headers=admin_headers).status_code
        == 404
    )
