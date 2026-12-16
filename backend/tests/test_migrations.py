"""The migrations must apply to an empty database and be reversible."""

from __future__ import annotations

import psycopg
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.core.config import get_settings
from tests.conftest import _ADMIN_URL, _recreate_database, alembic_config

DB_NAME = "knowledge_base_migration_test"


def test_upgrade_and_downgrade() -> None:
    _recreate_database(_ADMIN_URL, DB_NAME)
    url = get_settings().database_url.rsplit("/", 1)[0] + f"/{DB_NAME}"
    config = alembic_config(url)
    engine = create_engine(url)
    try:
        command.upgrade(config, "head")
        tables = set(inspect(engine).get_table_names())
        assert {"users", "categories", "documents", "chunks", "queries"} <= tables

        indexes = {i["name"] for i in inspect(engine).get_indexes("chunks")}
        assert "ix_chunks_embedding_hnsw" in indexes
        with engine.connect() as connection:
            method = connection.scalar(
                text(
                    "select am.amname from pg_class c join pg_am am on am.oid = c.relam "
                    "where c.relname = 'ix_chunks_embedding_hnsw'"
                )
            )
        assert method == "hnsw"

        command.downgrade(config, "base")
        assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    finally:
        engine.dispose()
        with psycopg.connect(_ADMIN_URL, autocommit=True) as connection:
            connection.execute(f'DROP DATABASE IF EXISTS "{DB_NAME}" WITH (FORCE)')
