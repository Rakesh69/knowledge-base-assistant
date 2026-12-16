from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, Query, Response, UploadFile

from app.api.deps import AdminUser, CurrentUser, DbDep, IngestionDep, SettingsDep
from app.models import DocumentStatus
from app.schemas.document import DocumentList, DocumentOut, DocumentUpdate
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=202)
def upload_document(
    background_tasks: BackgroundTasks,
    admin: AdminUser,
    db: DbDep,
    settings: SettingsDep,
    ingestion: IngestionDep,
    file: Annotated[UploadFile, File(description="PDF, DOCX, TXT or Markdown")],
    category_id: Annotated[int | None, Form()] = None,
) -> DocumentOut:
    """Store the file and index it in the background. Poll the document's `status`."""
    content = file.file.read(settings.max_upload_bytes + 1)
    document = document_service.create_from_upload(
        db,
        settings,
        filename=file.filename,
        content=content,
        category_id=category_id,
        user=admin,
    )
    background_tasks.add_task(ingestion.ingest, document.id)
    return DocumentOut.model_validate(document)


@router.get("", response_model=DocumentList)
def list_documents(
    _: CurrentUser,
    db: DbDep,
    category_id: int | None = None,
    status: DocumentStatus | None = None,
    q: Annotated[str | None, Query(max_length=200, description="Filename contains")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentList:
    items, total = document_service.list_documents(
        db, category_id=category_id, status=status, search=q, limit=limit, offset=offset
    )
    return DocumentList(items=[DocumentOut.model_validate(d) for d in items], total=total)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, _: CurrentUser, db: DbDep) -> DocumentOut:
    return DocumentOut.model_validate(document_service.get_document(db, document_id))


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(document_id: int, body: DocumentUpdate, _: AdminUser, db: DbDep) -> DocumentOut:
    return DocumentOut.model_validate(document_service.update_document(db, document_id, body))


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: int, _: AdminUser, db: DbDep) -> Response:
    document_service.delete_document(db, document_id)
    return Response(status_code=204)


@router.post("/{document_id}/reindex", response_model=DocumentOut, status_code=202)
def reindex_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    _: AdminUser,
    db: DbDep,
    ingestion: IngestionDep,
) -> DocumentOut:
    document = document_service.mark_for_reindex(db, document_id)
    background_tasks.add_task(ingestion.ingest, document.id)
    return DocumentOut.model_validate(document)
