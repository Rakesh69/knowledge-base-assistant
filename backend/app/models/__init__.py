"""Import every model so `Base.metadata` is complete (Alembic and tests rely on this)."""

from app.models.category import Category
from app.models.chunk import Chunk
from app.models.document import Document, DocumentStatus
from app.models.query import Query
from app.models.user import Role, User

__all__ = ["Category", "Chunk", "Document", "DocumentStatus", "Query", "Role", "User"]
