"""Version 2: add user-specific job scoring storage."""

import sqlite3
from pathlib import Path
from config import settings

MIGRATION_VERSION = 2


def migrate_database(database_path=None):
    path = Path(database_path or settings.DATABASE_PATH)

    if not path.exists():
        raise FileNotFoundError(path)

    conn = sqlite3.connect(path, timeout=60)
    conn.row_factory = sqlite3.Row

    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")

        required_tables = ("users", "jobs", "schema_migrations")
        for table in required_tables:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,)
            ).fetchone()

            if not exists:
                raise RuntimeError(f"Required table missing: {table}")

        version_one = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=1"
        ).fetchone()

        if not version_one:
            raise RuntimeError(
                "Migration version 1 must be applied before version 2."
            )

        applied = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=?",
            (MIGRATION_VERSION,)
        ).fetchone()

        if applied:
            conn.rollback()
            return {
                "status": "already_applied",
                "version": MIGRATION_VERSION
            }

        existing_table = conn.execute(
            "SELECT 1 FROM sqlite_master "
            "WHERE type='table' AND name='user_job_scores'"
        ).fetchone()

        if existing_table:
            raise RuntimeError(
                "user_job_scores already exists but migration version 2 "
                "is not recorded. Stopping for manual inspection."
            )

        conn.execute("""
            CREATE TABLE user_job_scores (
                user_id INTEGER NOT NULL,
                job_id INTEGER NOT NULL,
                relevance_score REAL NOT NULL,
                score_breakdown TEXT NOT NULL DEFAULT '{}',
                scoring_version TEXT,
                scored_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                PRIMARY KEY (user_id, job_id),

                FOREIGN KEY (user_id)
                    REFERENCES users(id) ON DELETE CASCADE,

                FOREIGN KEY (job_id)
                    REFERENCES jobs(id) ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE INDEX idx_user_job_scores_user_score
            ON user_job_scores(user_id, relevance_score DESC)
        """)

        conn.execute("""
            CREATE INDEX idx_user_job_scores_job
            ON user_job_scores(job_id)
        """)

        conn.execute(
            "INSERT INTO schema_migrations(version) VALUES (?)",
            (MIGRATION_VERSION,)
        )

        fk_errors = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if fk_errors:
            raise RuntimeError(
                f"Foreign-key validation failed: {fk_errors[:5]}"
            )

        conn.commit()

        return {
            "status": "migrated",
            "version": MIGRATION_VERSION,
            "table": "user_job_scores"
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    result = migrate_database()
    print("Migration result:", result)

    conn = sqlite3.connect(settings.DATABASE_PATH)
    try:
        print("Table columns:")
        for row in conn.execute("PRAGMA table_info(user_job_scores)"):
            print(f"  {row[1]}: {row[2]}")

        print("Indexes:")
        for row in conn.execute(
            "PRAGMA index_list(user_job_scores)"
        ):
            print(" ", row[1])

        print(
            "Migration versions:",
            conn.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        )

        print(
            "Database integrity:",
            conn.execute("PRAGMA integrity_check").fetchone()[0]
        )

        print(
            "Foreign-key errors:",
            len(conn.execute("PRAGMA foreign_key_check").fetchall())
        )
    finally:
        conn.close()
