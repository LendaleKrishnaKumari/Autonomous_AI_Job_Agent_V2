
import sqlite3
from pathlib import Path

import pytest

from database import restore_from_supabase as restore_module


REQUIRED_TABLES = {
    "jobs",
    "applications",
    "contacts",
    "emails",
    "runs",
    "agent_memory",
    "hr_contacts",
    "daily_stats",
    "drip_outreach",
    "application_status_history",
}


PERSONAL_TABLES = {
    "applications",
    "contacts",
    "emails",
    "hr_contacts",
    "drip_outreach",
    "agent_memory",
}


def create_snapshot(path, *, include_auth=True, include_migrations=True,
                    missing_owner_table=None):
    """Create a minimal SQLite snapshot for restore validation tests."""

    connection = sqlite3.connect(path)

    try:
        for table in REQUIRED_TABLES:
            if table in PERSONAL_TABLES and include_auth:
                if table == missing_owner_table:
                    connection.execute(
                        f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)"
                    )
                else:
                    connection.execute(
                        f"""
                        CREATE TABLE {table} (
                            id INTEGER PRIMARY KEY,
                            user_id INTEGER
                        )
                        """
                    )
            else:
                connection.execute(
                    f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)"
                )

        if include_auth:
            connection.execute(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1
                )
                """
            )

        if include_migrations:
            connection.execute(
                """
                CREATE TABLE schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT
                )
                """
            )
            connection.execute(
                """
                INSERT INTO schema_migrations (version, applied_at)
                VALUES (1, '2026-12-02')
                """
            )

        connection.commit()

    finally:
        connection.close()


class MockResponse:
    def __init__(self, database_path):
        self.database_path = Path(database_path)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self.database_path.read_bytes()


def mock_supabase_download(monkeypatch, snapshot_path):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "test-secret")

    monkeypatch.setattr(
        restore_module.requests,
        "get",
        lambda *args, **kwargs: MockResponse(snapshot_path),
    )


@pytest.mark.parametrize(
    "snapshot_options",
    [
        {"include_auth": False, "include_migrations": True},
        {"include_auth": True, "include_migrations": False},
        {"include_auth": True, "include_migrations": True,
         "missing_owner_table": "applications"},
        {"include_auth": True, "include_migrations": True,
         "missing_owner_table": "contacts"},
        {"include_auth": True, "include_migrations": True,
         "missing_owner_table": "emails"},
        {"include_auth": True, "include_migrations": True,
         "missing_owner_table": "hr_contacts"},
        {"include_auth": True, "include_migrations": True,
         "missing_owner_table": "drip_outreach"},
        {"include_auth": True, "include_migrations": True,
         "missing_owner_table": "agent_memory"},
    ],
)
def test_restore_rejects_snapshot_without_complete_auth_schema(
    tmp_path, monkeypatch, snapshot_options
):
    snapshot = tmp_path / "outdated_snapshot.db"
    create_snapshot(snapshot, **snapshot_options)
    mock_supabase_download(monkeypatch, snapshot)

    target = tmp_path / "existing_database.db"
    original_content = b"existing-database-must-not-be-replaced"
    target.write_bytes(original_content)

    with pytest.raises(RuntimeError):
        restore_module.restore_database_from_supabase(
            database_path=target
        )

    assert target.read_bytes() == original_content


def test_restore_accepts_valid_multi_user_snapshot(tmp_path, monkeypatch):
    snapshot = tmp_path / "valid_snapshot.db"
    create_snapshot(snapshot)
    mock_supabase_download(monkeypatch, snapshot)

    target = tmp_path / "restored_database.db"

    result = restore_module.restore_database_from_supabase(
        database_path=target
    )

    assert result is True
    assert target.exists()

    connection = sqlite3.connect(target)

    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        assert "users" in tables
        assert "schema_migrations" in tables

        for table in PERSONAL_TABLES:
            columns = {
                row[1]
                for row in connection.execute(
                    f"PRAGMA table_info({table})"
                )
            }
            assert "user_id" in columns

    finally:
        connection.close()
