from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import DocumentStatus
from app.schemas.category import CategoryRef


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    file_type: str
    size_bytes: int
    status: DocumentStatus
    error: str | None
    chunk_count: int
    category: CategoryRef | None
    uploaded_by: int | None
    created_at: datetime
    updated_at: datetime


class DocumentList(BaseModel):
    items: list[DocumentOut]
    total: int


class DocumentUpdate(BaseModel):
    """Both fields are optional. Send `"category_id": null` to remove the category."""

    model_config = ConfigDict(str_strip_whitespace=True)

    filename: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: int | None = None
