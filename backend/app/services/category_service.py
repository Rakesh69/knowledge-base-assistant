from __future__ import annotations

from sqlalchemy import func, literal, select, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Category, Chunk, Document
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate


def _out(category: Category, count: int) -> CategoryOut:
    return CategoryOut(
        id=category.id, name=category.name, description=category.description, document_count=count
    )


def list_categories(db: Session) -> list[CategoryOut]:
    counts = (
        select(Document.category_id, func.count().label("n"))
        .group_by(Document.category_id)
        .subquery()
    )
    rows = db.execute(
        select(Category, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.category_id == Category.id)
        .order_by(func.lower(Category.name))
    )
    return [_out(category, count) for category, count in rows]


def get_category(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise NotFoundError("Category not found.")
    return category


def create_category(db: Session, data: CategoryCreate) -> CategoryOut:
    category = Category(name=data.name, description=data.description)
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"A category named '{data.name}' already exists.") from exc
    return _out(category, 0)


def set_chunk_category(db: Session, document_ids: list[int], name: str | None) -> None:
    """Keep the denormalised `category` in chunk metadata in sync with the document."""
    if not document_ids:
        return
    db.execute(
        update(Chunk)
        .where(Chunk.document_id.in_(document_ids))
        .values(meta=Chunk.meta.op("||")(literal({"category": name}, JSONB)))
    )


def update_category(db: Session, category_id: int, data: CategoryUpdate) -> CategoryOut:
    category = get_category(db, category_id)
    if data.name is not None and data.name != category.name:
        category.name = data.name
        ids = list(db.scalars(select(Document.id).where(Document.category_id == category.id)))
        set_chunk_category(db, ids, data.name)
    if "description" in data.model_fields_set:
        category.description = data.description
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"A category named '{data.name}' already exists.") from exc
    count = db.scalar(select(func.count()).where(Document.category_id == category.id)) or 0
    return _out(category, count)


def delete_category(db: Session, category_id: int) -> None:
    """Delete a category. Its documents are kept and become uncategorised."""
    category = get_category(db, category_id)
    ids = list(db.scalars(select(Document.id).where(Document.category_id == category.id)))
    set_chunk_category(db, ids, None)
    db.delete(category)
    db.commit()
