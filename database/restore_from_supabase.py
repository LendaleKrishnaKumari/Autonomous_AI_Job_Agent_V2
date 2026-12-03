
"""
Restore the hosted SQLite database from a private Supabase Storage backup.
"""

import logging
import os
import sqlite3
import tempfile
from pathlib import Path

import requests

from config import settings

logger = logging.getLogger(__name__)

BUCKET_NAME = "agent-db-backups"
OBJECT_PATH = "snapshots/job_agent_snapshot_20261201.db"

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

REQUIRED_AUTH_TABLES = {
    "users",
    "schema_migrations",
}

PERSONAL_TABLES = {
    "applications",
    "contacts",
    "emails",
    "hr_contacts",
    "drip_outreach",
    "agent_memory",
}

REQUIRED_MIGRATION_VERSION = 1

def restore_database_from_supabase(database_path=None):
    """
    Download, validate, and install the hosted database snapshot.

    An optional destination allows safe testing without replacing
    the normal local development database.
    """

    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    secret_key = os.getenv("SUPABASE_SECRET_KEY", "")

    if not supabase_url or not secret_key:
        raise RuntimeError("Supabase credentials are missing.")

    target_path = Path(
        database_path if database_path is not None
        else settings.DATABASE_PATH
    )

    target_path.parent.mkdir(parents=True, exist_ok=True)

    endpoint = (
        f"{supabase_url}/storage/v1/object/"
        f"{BUCKET_NAME}/{OBJECT_PATH}"
    )

    headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
    }

    temporary_path = None

    try:
        # Create a temporary file in the target directory.
        # Close its handle before downloading or validating it.
        with tempfile.NamedTemporaryFile(
            suffix=".db",
            dir=target_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)

        # Download the backup.
        with requests.get(
            endpoint,
            headers=headers,
            stream=True,
            timeout=(15, 120),
        ) as response:
            response.raise_for_status()

            with temporary_path.open("wb") as output:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if chunk:
                        output.write(chunk)

        if temporary_path.stat().st_size == 0:
            raise RuntimeError("Downloaded database file is empty.")

        # Validate SQLite integrity and required tables.
        connection = sqlite3.connect(temporary_path)

        try:
            integrity = connection.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            if integrity != "ok":
                raise RuntimeError(
                    f"Database integrity check failed: {integrity}"
                )

            existing_tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table'"
                ).fetchall()
            }

            missing_tables = REQUIRED_TABLES - existing_tables

            if missing_tables:
                raise RuntimeError(
                    f"Database is missing required tables: "
                    f"{sorted(missing_tables)}"
                )
                        # Validate multi-user authentication schema.
            missing_auth_tables = (
                REQUIRED_AUTH_TABLES - existing_tables
            )

            if missing_auth_tables:
                raise RuntimeError(
                    "Database is missing required authentication "
                    f"tables: {sorted(missing_auth_tables)}"
                )

            # Validate ownership columns on every personal table.
            for table in PERSONAL_TABLES:
                columns = {
                    row[1]
                    for row in connection.execute(
                        f"PRAGMA table_info({table})"
                    ).fetchall()
                }

                if "user_id" not in columns:
                    raise RuntimeError(
                        f"Database table '{table}' is missing "
                        "the required user_id ownership column."
                    )

            # Validate that the multi-user migration was applied.
            migration_versions = {
                row[0]
                for row in connection.execute(
                    "SELECT version FROM schema_migrations"
                ).fetchall()
            }

            if REQUIRED_MIGRATION_VERSION not in migration_versions:
                raise RuntimeError(
                    "Database does not contain the required "
                    f"migration version {REQUIRED_MIGRATION_VERSION}."
                )

        finally:
            connection.close()

        # Install only after successful validation.
        os.replace(temporary_path, target_path)
        temporary_path = None

        logger.info(
            "Supabase database restored successfully. "
            "Validated %s required tables.",
            len(REQUIRED_TABLES),
        )

        return True

    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()
