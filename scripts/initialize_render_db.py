"""Initialize the Render database and apply required multi-user migrations."""

import os
import sys
from pathlib import Path

# Ensure the project root is importable when this file is run directly.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from database import db_manager, auth_manager
from database.migrate_multi_user import migrate_database as migrate_multi_user
from database.migrate_user_job_scores import migrate_database as migrate_job_scores
from database.migrate_run_ownership import migrate_database as migrate_run_ownership


def main():
    database_path = db_manager.DATABASE_PATH

    print("[Render Init] Initializing application database...")
    db_manager.init_db()

    print("[Render Init] Initializing authentication database...")
    auth_manager.init_auth_db()

    admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    if not admin_email:
        raise RuntimeError("ADMIN_EMAIL must be configured in Render.")

    admin = auth_manager.get_user_by_email(admin_email)

    if admin and admin.role == "admin" and admin.is_active:
        print("[Render Init] Configured administrator already exists.")
    else:
        bootstrap_password = os.getenv("ADMIN_BOOTSTRAP_PASSWORD", "")
        bootstrap_token = os.getenv("ADMIN_BOOTSTRAP_TOKEN", "")

        if not bootstrap_password or not bootstrap_token:
            raise RuntimeError(
                "Administrator setup is incomplete. Configure "
                "ADMIN_BOOTSTRAP_PASSWORD and ADMIN_BOOTSTRAP_TOKEN "
                "in Render before the first deployment."
            )

        print("[Render Init] Creating the configured administrator...")
        admin = auth_manager.bootstrap_admin(
            admin_email,
            bootstrap_password,
            bootstrap_token,
        )

    if not admin or admin.role != "admin" or not admin.is_active:
        raise RuntimeError("Configured administrator is missing or inactive.")

    print("[Render Init] Applying migration 1...")
    result = migrate_multi_user(
        database_path=database_path,
        admin_user_id=int(admin.id),
    )
    print(f"[Render Init] Migration 1: {result['status']}")

    print("[Render Init] Applying migration 2...")
    result = migrate_job_scores(database_path=database_path)
    print(f"[Render Init] Migration 2: {result['status']}")

    print("[Render Init] Applying migration 3...")
    result = migrate_run_ownership(database_path=database_path)
    print(f"[Render Init] Migration 3: {result['status']}")

    # Confirm that the required ownership column exists.
    with db_manager.get_connection() as conn:
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(runs)").fetchall()
        }
        if "user_id" not in columns:
            raise RuntimeError("Database initialization failed: runs.user_id is missing.")

    print("[Render Init] Database initialization completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[Render Init] FAILED: {exc}", file=sys.stderr)
        raise
