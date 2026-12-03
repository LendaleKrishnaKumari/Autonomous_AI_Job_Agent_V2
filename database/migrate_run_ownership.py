"""Version 3: add optional user ownership to agent runs."""

import sqlite3
from pathlib import Path
from config import settings

MIGRATION_VERSION = 3


def migrate_database(database_path=None):
    path = Path(database_path or settings.DATABASE_PATH)
    if not path.exists():
        raise FileNotFoundError(path)

    conn = sqlite3.connect(path, timeout=60)
    conn.row_factory = sqlite3.Row

    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")

        required = ("users", "runs", "schema_migrations")
        for table in required:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()
            if not exists:
                raise RuntimeError(f"Required table missing: {table}")

        v1 = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=1"
        ).fetchone()
        v2 = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=2"
        ).fetchone()
        if not v1 or not v2:
            raise RuntimeError("Migrations 1 and 2 must be applied first.")

        applied = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=?",
            (MIGRATION_VERSION,),
        ).fetchone()
        if applied:
            conn.rollback()
            return {"status": "already_applied", "version": MIGRATION_VERSION}

        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(runs)")
        }
        if "user_id" in columns:
            raise RuntimeError(
                "runs.user_id already exists but migration 3 is not recorded. "
                "Stopping for inspection."
            )

        conn.execute(
            "ALTER TABLE runs ADD COLUMN user_id INTEGER "
            "REFERENCES users(id) ON DELETE SET NULL"
        )
        conn.execute(
            "CREATE INDEX idx_runs_user_started "
            "ON runs(user_id, started_at DESC, id DESC)"
        )
        conn.execute(
            "INSERT INTO schema_migrations(version) VALUES (?)",
            (MIGRATION_VERSION,),
        )

        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise RuntimeError(
                f"Foreign-key validation failed: {fk_errors[:5]}"
            )

        conn.commit()
        return {
            "status": "migrated",
            "version": MIGRATION_VERSION,
            "column": "runs.user_id",
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    print(migrate_database())
