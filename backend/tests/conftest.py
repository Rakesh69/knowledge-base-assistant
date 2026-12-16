"""Test setup: a real PostgreSQL + pgvector database and the offline demo providers.

Start the database first:  `docker compose up -d db`  (from the repository root).
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

# These must be set before any `app` module is imported (settings and the DB engine are
# created at import time). Environment variables take priority over `.env` files.
_TEST_DB = "knowledge_base_test"
_DEFAULT_ADMIN_URL = "postgresql://postgres:postgres@localhost:5434/postgres"
_ADMIN_URL = os.environ.get("TEST_DATABASE_ADMIN_URL", _DEFAULT_ADMIN_URL)
_TEST_URL = _ADMIN_URL.rsplit("/", 1)[0] + f"/{_TEST_DB}"
_UPLOAD_DIR = tempfile.mkdtemp(prefix="kb-test-uploads-")

os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": _TEST_URL,
        "LLM_PROVIDER": "demo",
        "EMBEDDING_PROVIDER": "demo",
        "EMBEDDING_DIMENSIONS": "1536",
        "MIN_SIMILARITY": "0.1",
        "JWT_SECRET": "test-secret-test-secret-test-secret",
        "ADMIN_EMAIL": "",
        "ADMIN_PASSWORD": "",
        "ALLOW_REGISTRATION": "true",
        "UPLOAD_DIR": _UPLOAD_DIR,
        "MAX_UPLOAD_MB": "1",
    }
)

import psycopg  # noqa: E402
import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.core.config import BACKEND_DIR, get_settings  # noqa: E402
from app.core.database import SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Role, User  # noqa: E402
from app.services import auth_service  # noqa: E402


def alembic_config(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.cmd_opts = type("Opts", (), {"x": [f"url={url}"]})()  # read by alembic/env.py
    return config


def _recreate_database(admin_url: str, name: str) -> None:
    with psycopg.connect(admin_url, autocommit=True) as connection:
        connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        connection.execute(f'CREATE DATABASE "{name}"')


@pytest.fixture(scope="session", autouse=True)
def _database() -> Iterator[None]:
    try:
        _recreate_database(_ADMIN_URL.replace("+psycopg", ""), _TEST_DB)
    except psycopg.OperationalError as exc:
        pytest.exit(
            f"Cannot reach the test database ({exc}).\n"
            "Start it with `docker compose up -d db` or set TEST_DATABASE_ADMIN_URL.",
            returncode=2,
        )
    # Building the schema with the real migrations also verifies them on every run.
    command.upgrade(alembic_config(get_settings().database_url), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables(_database: None) -> Iterator[None]:
    yield
    with engine.begin() as connection:
        connection.execute(
            text("TRUNCATE users, categories, documents, chunks, queries RESTART IDENTITY CASCADE")
        )
    for path in Path(_UPLOAD_DIR).glob("*"):
        path.unlink(missing_ok=True)


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


def _make_user(db: Session, email: str, role: Role) -> tuple[User, dict[str, str]]:
    user = auth_service.create_user(
        db, email=email, name=email.split("@")[0].title(), password="Password123!", role=role
    )
    token = create_access_token(user.id, role.value, get_settings())
    return user, {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin(db: Session) -> tuple[User, dict[str, str]]:
    return _make_user(db, "admin@example.com", Role.ADMIN)


@pytest.fixture
def employee(db: Session) -> tuple[User, dict[str, str]]:
    return _make_user(db, "employee@example.com", Role.EMPLOYEE)


@pytest.fixture
def admin_headers(admin: tuple[User, dict[str, str]]) -> dict[str, str]:
    return admin[1]


@pytest.fixture
def employee_headers(employee: tuple[User, dict[str, str]]) -> dict[str, str]:
    return employee[1]


def upload(
    client: TestClient,
    headers: dict[str, str],
    filename: str,
    content: bytes,
    category_id: int | None = None,
):
    data = {"category_id": str(category_id)} if category_id else {}
    return client.post(
        "/api/documents", headers=headers, files={"file": (filename, content)}, data=data
    )
