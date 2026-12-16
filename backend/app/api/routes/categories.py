from __future__ import annotations

from fastapi import APIRouter, Response

from app.api.deps import AdminUser, CurrentUser, DbDep
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate
from app.services import category_service

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
def list_categories(_: CurrentUser, db: DbDep) -> list[CategoryOut]:
    return category_service.list_categories(db)


@router.post("", response_model=CategoryOut, status_code=201)
def create_category(body: CategoryCreate, _: AdminUser, db: DbDep) -> CategoryOut:
    return category_service.create_category(db, body)


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, body: CategoryUpdate, _: AdminUser, db: DbDep) -> CategoryOut:
    return category_service.update_category(db, category_id, body)


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: int, _: AdminUser, db: DbDep) -> Response:
    category_service.delete_category(db, category_id)
    return Response(status_code=204)
