"""Load the sample documents into the knowledge base.

    python -m app.seed [path-to-sample-docs]

Each sub-folder becomes a category (hr -> "HR"). Needs a migrated database and a configured
embedding provider (`EMBEDDING_PROVIDER=demo` works without API keys). Safe to run again:
files that are already indexed are skipped.
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import select

from app.api.deps import get_embeddings
from app.core.config import BACKEND_DIR, get_settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging
from app.models import Category, Document, Role, User
from app.services import auth_service, document_service
from app.services.ingestion_service import IngestionService

DEFAULT_DIR = BACKEND_DIR.parent / "sample-docs"
ACRONYMS = {"hr": "HR", "it": "IT"}


def seed(directory: Path) -> int:
    settings = get_settings()
    ingestion = IngestionService(SessionLocal, get_embeddings, settings)
    added = 0
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.role == Role.ADMIN))
        if admin is None:
            auth_service.seed_admin(db, settings)
            admin = db.scalar(select(User).where(User.role == Role.ADMIN))
        if admin is None:
            raise SystemExit("No admin user. Set ADMIN_EMAIL and ADMIN_PASSWORD first.")

        for folder in sorted(p for p in directory.iterdir() if p.is_dir()):
            name = ACRONYMS.get(folder.name, folder.name.replace("-", " ").title())
            category = db.scalar(select(Category).where(Category.name == name))
            if category is None:
                category = Category(name=name)
                db.add(category)
                db.commit()
            for file in sorted(folder.iterdir()):
                if not file.is_file() or file.name.startswith("."):
                    continue
                exists = db.scalar(select(Document.id).where(Document.filename == file.name))
                if exists:
                    continue
                document = document_service.create_from_upload(
                    db,
                    settings,
                    filename=file.name,
                    content=file.read_bytes(),
                    category_id=category.id,
                    user=admin,
                )
                ingestion.ingest(document.id)
                added += 1
                print(f"indexed {folder.name}/{file.name}")
    return added


if __name__ == "__main__":
    configure_logging("WARNING")
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    print(f"{seed(target)} document(s) added")
