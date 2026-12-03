
import sqlite3
from pathlib import Path

import pytest

from tools import backup_and_upload_database as backup_module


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


def create_source_database(
    path,
    *,
    include_auth=True,
    include_migrations=True,
    missing_owner_table=None,
):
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


class MockUploadResponse:
    status_code = 200

    def raise_for_status(self):
        pass


def configure_backup(
    monkeypatch,
    tmp_path,
    source_path,
):
    backup_directory = tmp_path / "backup_data"
    backup_directory.mkdir()

    monkeypatch.setattr(
        backup_module,
        "PROJECT_ROOT",
        tmp_path,
    )

    monkeypatch.setattr(
        backup_module.settings,
        "DATABASE_PATH",
        source_path,
    )

    monkeypatch.setenv(
        "SUPABASE_URL",
        "https://example.supabase.co",
    )
    monkeypatch.setenv(
        "SUPABASE_SECRET_KEY",
        "test-secret",
    )

    upload_calls = []

    def fake_post(*args, **kwargs):
        data = kwargs.get("data")

        uploaded_bytes = (
            data.read()
            if hasattr(data, "read")
            else data
        )

        upload_calls.append(
            (
                args,
                {
                    **kwargs,
                    "uploaded_bytes": uploaded_bytes,
                },
            )
        )

        return MockUploadResponse()

    monkeypatch.setattr(
        backup_module.requests,
        "post",
        fake_post,
    )

    return upload_calls


@pytest.mark.parametrize(
    "database_options",
    [
        {"include_auth": False, "include_migrations": True},
        {"include_auth": True, "include_migrations": False},
        {
            "include_auth": True,
            "include_migrations": True,
            "missing_owner_table": "applications",
        },
        {
            "include_auth": True,
            "include_migrations": True,
            "missing_owner_table": "contacts",
        },
        {
            "include_auth": True,
            "include_migrations": True,
            "missing_owner_table": "emails",
        },
        {
            "include_auth": True,
            "include_migrations": True,
            "missing_owner_table": "hr_contacts",
        },
        {
            "include_auth": True,
            "include_migrations": True,
            "missing_owner_table": "drip_outreach",
        },
        {
            "include_auth": True,
            "include_migrations": True,
            "missing_owner_table": "agent_memory",
        },
    ],
)
def test_backup_rejects_incomplete_multi_user_database(
    tmp_path,
    monkeypatch,
    database_options,
):
    source = tmp_path / "source.db"
    create_source_database(source, **database_options)

    upload_calls = configure_backup(
        monkeypatch,
        tmp_path,
        source,
    )

    with pytest.raises(RuntimeError):
        backup_module.main()

    assert upload_calls == []


def test_backup_uploads_valid_multi_user_database(
    tmp_path,
    monkeypatch,
):
    source = tmp_path / "source.db"
    create_source_database(source)

    upload_calls = configure_backup(
        monkeypatch,
        tmp_path,
        source,
    )

    backup_module.main()

    assert len(upload_calls) == 1

    uploaded_bytes = upload_calls[0][1]["uploaded_bytes"]

    assert uploaded_bytes.startswith(b"SQLite format 3\x00")
    assert len(uploaded_bytes) > 0

    # Temporary backup must be removed after upload.
    assert not list((tmp_path / "data").glob("*.db"))
