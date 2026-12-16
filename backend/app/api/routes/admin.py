from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import AdminUser, DbDep
from app.schemas.admin import AdminStats
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats", response_model=AdminStats)
def stats(_: AdminUser, db: DbDep) -> AdminStats:
    """Dashboard data: totals, usage over time, top questions and failed documents."""
    return admin_service.get_stats(db)
