"""
Versioned multi-user ownership migration.

Run only after creating the administrator account:
    python -m database.migrate_multi_user

The migration is transactional and should first be tested on a COPY of the
production SQLite database. It preserves existing IDs and assigns legacy
personal records to the administrator. Jobs, runs and daily_stats remain shared.
"""
import os
import sqlite3
from pathlib import Path

from config import settings

MIGRATION_VERSION = 1
PERSONAL_TABLES = (
    "applications", "contacts", "emails", "hr_contacts", "drip_outreach",
    "agent_memory",
)


def _columns(conn, table):
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}


def _table_exists(conn, table):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone() is not None


def migrate_database(database_path=None, admin_user_id=None):
    path = Path(database_path or settings.DATABASE_PATH)
    if admin_user_id is None:
        raise ValueError("admin_user_id is required; bootstrap the admin first.")
    if not path.exists():
        raise FileNotFoundError(path)

    conn = sqlite3.connect(path, timeout=60)
    conn.row_factory = sqlite3.Row
    try:
        # SQLite cannot change foreign_keys while a transaction is active.
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("BEGIN IMMEDIATE")

        if not _table_exists(conn, "users"):
            raise RuntimeError("users table missing; initialize authentication first.")
        admin = conn.execute(
            "SELECT id, role, is_active FROM users WHERE id=?",
            (admin_user_id,),
        ).fetchone()

        if (
            admin is None
            or admin["role"] != "admin"
            or not admin["is_active"]
        ):
            raise RuntimeError(
                "admin_user_id must identify an active administrator."
            )

        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        done = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=?",
            (MIGRATION_VERSION,),
        ).fetchone()
        if done:
            conn.rollback()
            return {"status": "already_applied", "version": MIGRATION_VERSION}

        required = set(PERSONAL_TABLES)
        missing = [t for t in required if not _table_exists(conn, t)]
        if missing:
            raise RuntimeError(f"Required tables missing: {', '.join(sorted(missing))}")

        # Simple owner columns. Legacy records are assigned to the admin.
        for table in ("emails", "hr_contacts", "drip_outreach"):
            if "user_id" not in _columns(conn, table):
                conn.execute(f"ALTER TABLE {table} ADD COLUMN user_id INTEGER")
            conn.execute(f"UPDATE {table} SET user_id=? WHERE user_id IS NULL",
                         (admin_user_id,))

        # Rebuild tables whose old global uniqueness constraints prevent sharing.
        if "user_id" not in _columns(conn, "applications") or \
           "job_id" in _unique_single_columns(conn, "applications"):
            _rebuild_applications(conn, admin_user_id)

        if "user_id" not in _columns(conn, "contacts") or \
           "email" in _unique_single_columns(conn, "contacts"):
            _rebuild_contacts(conn, admin_user_id)

        if "user_id" not in _columns(conn, "hr_contacts") or \
           _has_unique_exact(conn, "hr_contacts", ("email", "company")):
            _rebuild_hr_contacts(conn, admin_user_id)

        if "user_id" not in _columns(conn, "drip_outreach") or \
           _has_unique_exact(conn, "drip_outreach",
                             ("hr_contact_id", "job_id", "follow_up_number")):
            _rebuild_drip_outreach(conn, admin_user_id)

        # Memory is scoped by (user_id, memory_key), not a global key.
        if "user_id" not in _columns(conn, "agent_memory") or \
           "memory_key" in _unique_single_columns(conn, "agent_memory"):
            _rebuild_memory(conn, admin_user_id)

        # Ensure all migrated rows have an owner.
        for table in PERSONAL_TABLES:
            conn.execute(f"UPDATE {table} SET user_id=? WHERE user_id IS NULL",
                         (admin_user_id,))

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_applications_user
            ON applications(user_id)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_contacts_user
            ON contacts(user_id)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_emails_user
            ON emails(user_id)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_hr_contacts_user
            ON hr_contacts(user_id)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_drip_outreach_user
            ON drip_outreach(user_id)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_agent_memory_user
            ON agent_memory(user_id)
        """)
        # Recreate useful non-unique indexes dropped when legacy tables rebuild.
        conn.execute("CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_emails_status ON emails(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_hr_contacts_company ON hr_contacts(company)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_drip_outreach_status ON drip_outreach(status)")
        conn.execute(
            "INSERT INTO schema_migrations(version) VALUES (?)",
            (MIGRATION_VERSION,),
        )

        # Validate the complete migrated schema/data before committing.
        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise RuntimeError(f"Foreign-key validation failed: {fk_errors[:5]}")
        conn.commit()
        conn.execute("PRAGMA foreign_keys=ON")
        return {"status": "migrated", "version": MIGRATION_VERSION,
                "admin_user_id": int(admin_user_id)}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _unique_single_columns(conn, table):
    found = set()
    for idx in conn.execute(f"PRAGMA index_list({table})").fetchall():
        if idx["unique"]:
            cols = [r["name"] for r in conn.execute(
                f"PRAGMA index_info({idx['name']})"
            ).fetchall()]
            if len(cols) == 1:
                found.add(cols[0])
    return found


def _has_unique_exact(conn, table, expected):
    expected = tuple(expected)
    for idx in conn.execute(f"PRAGMA index_list({table})").fetchall():
        if idx["unique"]:
            cols = tuple(r["name"] for r in conn.execute(
                f"PRAGMA index_info({idx['name']})"
            ).fetchall())
            if cols == expected:
                return True
    return False


def _rebuild_applications(conn, owner):
    cols = _columns(conn, "applications")
    conn.execute("""
        CREATE TABLE applications_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            job_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            application_method TEXT,
            applied_at TIMESTAMP,
            confirmation_reference TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
            UNIQUE(user_id, job_id)
        )
    """)
    select_owner = "user_id" if "user_id" in cols else str(owner)
    conn.execute(f"""
        INSERT INTO applications_new
        SELECT id, {select_owner}, job_id, status, application_method,
               applied_at, confirmation_reference, notes, created_at, updated_at
        FROM applications
    """)
    conn.execute("DROP TABLE applications")
    conn.execute("ALTER TABLE applications_new RENAME TO applications")


def _rebuild_contacts(conn, owner):
    cols = _columns(conn, "contacts")
    conn.execute("""
        CREATE TABLE contacts_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT,
            email TEXT NOT NULL,
            company TEXT,
            role TEXT,
            source TEXT,
            verified INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(user_id, email)
        )
    """)
    select_owner = "user_id" if "user_id" in cols else str(owner)
    conn.execute(f"""
        INSERT INTO contacts_new
        SELECT id, {select_owner}, name, email, company, role, source,
               verified, created_at FROM contacts
    """)
    conn.execute("DROP TABLE contacts")
    conn.execute("ALTER TABLE contacts_new RENAME TO contacts")


def _rebuild_hr_contacts(conn, owner):
    cols = _columns(conn, "hr_contacts")
    conn.execute("""
        CREATE TABLE hr_contacts_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT,
            email TEXT NOT NULL,
            company TEXT,
            role TEXT,
            source TEXT,
            verified INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(user_id, email, company)
        )
    """)
    select_owner = "user_id" if "user_id" in cols else str(owner)
    conn.execute(f"""
        INSERT INTO hr_contacts_new
        SELECT id, {select_owner}, name, email, company, role, source,
               verified, created_at FROM hr_contacts
    """)
    conn.execute("DROP TABLE hr_contacts")
    conn.execute("ALTER TABLE hr_contacts_new RENAME TO hr_contacts")


def _rebuild_drip_outreach(conn, owner):
    cols = _columns(conn, "drip_outreach")
    conn.execute("""
        CREATE TABLE drip_outreach_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            hr_contact_id INTEGER NOT NULL,
            job_id INTEGER,
            follow_up_number INTEGER DEFAULT 1,
            subject TEXT,
            body TEXT,
            status TEXT DEFAULT 'draft',
            scheduled_at TIMESTAMP,
            sent_at TIMESTAMP,
            response_received INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (hr_contact_id) REFERENCES hr_contacts(id),
            FOREIGN KEY (job_id) REFERENCES jobs(id),
            UNIQUE(user_id, hr_contact_id, job_id, follow_up_number)
        )
    """)
    select_owner = "user_id" if "user_id" in cols else str(owner)
    conn.execute(f"""
        INSERT INTO drip_outreach_new
        SELECT id, {select_owner}, hr_contact_id, job_id, follow_up_number,
               subject, body, status, scheduled_at, sent_at,
               response_received, created_at FROM drip_outreach
    """)
    conn.execute("DROP TABLE drip_outreach")
    conn.execute("ALTER TABLE drip_outreach_new RENAME TO drip_outreach")


def _rebuild_memory(conn, owner):
    cols = _columns(conn, "agent_memory")
    conn.execute("""
        CREATE TABLE agent_memory_new (
            user_id INTEGER NOT NULL,
            memory_key TEXT NOT NULL,
            memory_value TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, memory_key),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    select_owner = "user_id" if "user_id" in cols else str(owner)
    conn.execute(f"""
        INSERT INTO agent_memory_new
        SELECT {select_owner}, memory_key, memory_value, updated_at
        FROM agent_memory
    """)
    conn.execute("DROP TABLE agent_memory")
    conn.execute("ALTER TABLE agent_memory_new RENAME TO agent_memory")


def main():
    from database.auth_manager import get_user_by_email
    admin_email = os.getenv("ADMIN_EMAIL", "lendaleammu@gmail.com").strip().lower()
    admin = get_user_by_email(admin_email)
    if not admin or not admin.is_admin:
        raise SystemExit(
            "Admin account not found. Run the protected bootstrap first; "
            "do not run this migration against the live database yet."
        )
    result = migrate_database(admin_user_id=int(admin.id))
    print(result)


if __name__ == "__main__":
    main()
