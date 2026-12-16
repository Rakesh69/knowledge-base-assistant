from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    ConflictError,
    FileTooLargeError,
    NotFoundError,
    ValidationFailed,
)
from app.models import Document, DocumentStatus, User
from app.rag.loaders import file_type_for
from app.schemas.document import DocumentUpdate
from app.services import category_service

logger = logging.getLogger(__name__)


def safe_filename(raw: str | None) -> str:
    """Drop any directory part and unusual characters from a client-supplied filename."""
    name = Path((raw or "").replace("\\", "/")).name.strip()
    name = re.sub(r"[^\w.\- ()]+", "_", name)
    return name[:255]


def create_from_upload(
    db: Session,
    settings: Settings,
    *,
    filename: str | None,
    content: bytes,
    category_id: int | None,
    user: User,
) -> Document:
    """Validate and store an uploaded file and create its `processing` document row."""
    name = safe_filename(filename)
    if not name:
        raise ValidationFailed("The uploaded file has no name.")
    file_type = file_type_for(name)
    if not content:
        raise ValidationFailed("The uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise FileTooLargeError(f"File is larger than {settings.max_upload_mb} MB.")
    if category_id is not None:
        category_service.get_category(db, category_id)

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    storage_path = settings.upload_dir / f"{uuid.uuid4().hex}{Path(name).suffix.lower()}"
    storage_path.write_bytes(content)

    document = Document(
        filename=name,
        file_type=file_type,
        size_bytes=len(content),
        status=DocumentStatus.PROCESSING,
        storage_path=str(storage_path),
        category_id=category_id,
        uploaded_by=user.id,
    )
    db.add(document)
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage_path.unlink(missing_ok=True)
        raise
    return document


def get_document(db: Session, document_id: int) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise NotFoundError("Document not found.")
    return document


def list_documents(
    db: Session,
    *,
    category_id: int | None = None,
    status: DocumentStatus | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Document], int]:
    conditions = []
    if category_id is not None:
        conditions.append(Document.category_id == category_id)
    if status is not None:
        conditions.append(Document.status == status)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(Document.filename.ilike(f"%{escaped}%", escape="\\"))

    total = db.scalar(select(func.count()).select_from(Document).where(*conditions)) or 0
    items = db.scalars(
        select(Document)
        .where(*conditions)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .limit(limit)
        .offset(offset)
    ).unique()
    return list(items), total


def update_document(db: Session, document_id: int, data: DocumentUpdate) -> Document:
    document = get_document(db, document_id)
    if data.filename is not None:
        name = safe_filename(data.filename)
        if not name:
            raise ValidationFailed("Invalid filename.")
        if file_type_for(name) != document.file_type:
            raise ValidationFailed("The file extension cannot change the document type.")
        document.filename = name
    if "category_id" in data.model_fields_set:
        category = category_service.get_category(db, data.category_id) if data.category_id else None
        document.category_id = category.id if category else None
        document.category = category
        category_service.set_chunk_category(db, [document.id], category.name if category else None)
    db.commit()
    db.refresh(document)
    return document


def delete_document(db: Session, document_id: int) -> None:
    document = get_document(db, document_id)
    path = Path(document.storage_path)
    db.delete(document)  # chunks are removed by ON DELETE CASCADE
    db.commit()
    path.unlink(missing_ok=True)


def mark_for_reindex(db: Session, document_id: int) -> Document:
    document = get_document(db, document_id)
    if document.status == DocumentStatus.PROCESSING:
        raise ConflictError("This document is already being processed.")
    if not Path(document.storage_path).exists():
        raise NotFoundError("The original file is no longer available; please upload it again.")
    document.status = DocumentStatus.PROCESSING
    document.error = None
    db.commit()
    return document
