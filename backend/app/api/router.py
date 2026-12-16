from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import admin, auth, categories, documents, health, rag

api_router = APIRouter(prefix="/api")
for module in (health, auth, categories, documents, rag, admin):
    api_router.include_router(module.router)
