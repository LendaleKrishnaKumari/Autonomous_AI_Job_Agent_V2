
"""
Database manager for Autonomous AI Job Application Agent.

Responsible for:
- SQLite connection management
- Schema initialization
- Persistent storage for jobs, applications, contacts, emails, runs and memory
"""

import json
import sqlite3
from pathlib import Path
from contextlib import contextmanager

from config import settings
from intelligence.application_lifecycle import is_valid_transition


# ==========================================================
# DATABASE CONNECTION
# ==========================================================

DATABASE_PATH = settings.DATABASE_PATH


@contextmanager
def get_connection():
    """Provide a managed SQLite connection."""

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# ==========================================================
# DATABASE INITIALIZATION
# ==========================================================

def init_db():
    """Create the database schema if it does not exist."""

    with get_connection() as conn:

        # --------------------------------------------------
        # JOBS
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_hash TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                company TEXT,
                location TEXT,
                job_url TEXT,
                source TEXT,
                description TEXT,
                employment_type TEXT,
                salary TEXT,
                relevance_score REAL,
                score_breakdown TEXT,
                discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                run_id INTEGER,
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)

        # --------------------------------------------------
        # APPLICATIONS
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'pending',
                application_method TEXT,
                applied_at TIMESTAMP,
                confirmation_reference TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (job_id) REFERENCES jobs(id)
                    ON DELETE CASCADE
            )
        """)


        # --------------------------------------------------
        # APPLICATION STATUS HISTORY
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS application_status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id INTEGER NOT NULL,
                previous_status TEXT,
                new_status TEXT NOT NULL,
                notes TEXT,
                changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (application_id)
                    REFERENCES applications(id)
                    ON DELETE CASCADE
            )
        """)


        # --------------------------------------------------
        # CONTACTS
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                email TEXT NOT NULL UNIQUE,
                company TEXT,
                role TEXT,
                source TEXT,
                verified INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # --------------------------------------------------
        # EMAILS
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                contact_id INTEGER,
                job_id INTEGER,
                subject TEXT,
                body TEXT,
                email_type TEXT,
                status TEXT DEFAULT 'draft',
                sent_at TIMESTAMP,
                response_received INTEGER DEFAULT 0,
                response_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (contact_id) REFERENCES contacts(id),
                FOREIGN KEY (job_id) REFERENCES jobs(id)
                    ON DELETE SET NULL
            )
        """)

                # --------------------------------------------------
        # EMAIL SCHEMA MIGRATION
        # --------------------------------------------------
        existing_email_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(emails)"
            ).fetchall()
        }

        if "recipient_email" not in existing_email_columns:
            conn.execute(
                "ALTER TABLE emails ADD COLUMN recipient_email TEXT"
            )

        # --------------------------------------------------
        # RUN HISTORY
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                status TEXT DEFAULT 'running',
                jobs_scraped INTEGER DEFAULT 0,
                jobs_filtered INTEGER DEFAULT 0,
                jobs_scored INTEGER DEFAULT 0,
                applications_attempted INTEGER DEFAULT 0,
                emails_sent INTEGER DEFAULT 0,
                error_message TEXT
            )
        """)

        # --------------------------------------------------
        # AGENT MEMORY
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_memory (
                memory_key TEXT PRIMARY KEY,
                memory_value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

                # --------------------------------------------------
        # HR CONTACTS
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS hr_contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                email TEXT NOT NULL,
                company TEXT,
                role TEXT,
                source TEXT,
                verified INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(email, company)
            )
        """)

        # --------------------------------------------------
        # DAILY STATISTICS
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stat_date DATE NOT NULL UNIQUE,
                run_id INTEGER,
                jobs_scraped INTEGER DEFAULT 0,
                jobs_filtered INTEGER DEFAULT 0,
                jobs_scored INTEGER DEFAULT 0,
                applications_attempted INTEGER DEFAULT 0,
                emails_sent INTEGER DEFAULT 0,
                hr_drips_sent INTEGER DEFAULT 0,
                failures INTEGER DEFAULT 0,
                duration_seconds REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (run_id) REFERENCES runs(id)
            )
        """)


        # --------------------------------------------------
        # DAILY STATISTICS SCHEMA MIGRATION
        # --------------------------------------------------
        existing_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(daily_stats)"
            ).fetchall()
        }

        new_columns = {
            "eligible_jobs": "INTEGER DEFAULT 0",
            "manual_review_jobs": "INTEGER DEFAULT 0",
            "ineligible_jobs": "INTEGER DEFAULT 0",
            "intelligence_analyzed": "INTEGER DEFAULT 0",
            "average_job_fit_score": "REAL DEFAULT 0",
        }

        for column_name, column_type in new_columns.items():
            if column_name not in existing_columns:
                conn.execute(
                    f"ALTER TABLE daily_stats ADD COLUMN "
                    f"{column_name} {column_type}"
                )


        # --------------------------------------------------
        # DRIP OUTREACH
        # --------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS drip_outreach (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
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
                FOREIGN KEY (hr_contact_id)
                    REFERENCES hr_contacts(id),
                FOREIGN KEY (job_id)
                    REFERENCES jobs(id),
                UNIQUE(hr_contact_id, job_id, follow_up_number)
            )
        """)

        # --------------------------------------------------
        # INDEXES
        # --------------------------------------------------
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_company
            ON jobs(company)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_score
            ON jobs(relevance_score)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_applications_status
            ON applications(status)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_emails_status
            ON emails(status)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_hr_contacts_company
            ON hr_contacts(company)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_drip_outreach_status
            ON drip_outreach(status)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_daily_stats_date
            ON daily_stats(stat_date)
        """)

    print(f"Database initialized: {DATABASE_PATH}")



# ==========================================================
# BASIC DATABASE UTILITIES
# ==========================================================

def fetch_all(query, parameters=()):
    """Execute a SELECT query and return all rows."""

    with get_connection() as conn:
        return conn.execute(query, parameters).fetchall()


def fetch_one(query, parameters=()):
    """Execute a SELECT query and return one row."""

    with get_connection() as conn:
        return conn.execute(query, parameters).fetchone()


def execute_query(query, parameters=()):
    """Execute an INSERT, UPDATE or DELETE query."""

    with get_connection() as conn:
        cursor = conn.execute(query, parameters)
        return cursor.lastrowid


# ==========================================================
# MULTI-USER OWNERSHIP HELPERS
# ==========================================================

def _has_user_id_column(conn, table):
    """Return whether a table has completed the multi-user migration."""
    return any(
        row["name"] == "user_id"
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    )

def _require_owner_if_migrated(conn, table, user_id):
    """Fail closed on migrated personal tables when owner is not supplied.

    Legacy single-user databases remain backward compatible until migrated.
    Once a table has a user_id column, callers must explicitly provide it.
    """
    scoped = _has_user_id_column(conn, table)
    if scoped and user_id is None:
        raise ValueError(f"user_id is required for multi-user {table} operations")
    return scoped

def require_user_scope(table, user_id=None):
    """Validate that migrated personal-table operations identify an owner.

    Legacy single-user databases remain compatible. Once a table has a
    user_id column, callers without an owner fail closed.
    """
    with get_connection() as conn:
        return _require_owner_if_migrated(conn, table, user_id)


def _owner_filter(scoped, user_id):
    return (" AND user_id = ?", (user_id,)) if scoped else ("", ())


def get_table_counts():
    """Return the current row count for each core table."""

    tables = [
        "jobs",
        "applications",
        "contacts",
        "emails",
        "runs",
        "agent_memory",
    ]

    counts = {}

    with get_connection() as conn:
        for table in tables:
            counts[table] = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

    return counts
# ==========================================================
# JOB OPERATIONS
# ==========================================================

def insert_job(job):
    """Insert a new job into the database.

    Returns:
        Inserted job ID if successful.
        None if the job already exists.
    """

    query = """
        INSERT OR IGNORE INTO jobs (
            job_hash,
            title,
            company,
            location,
            job_url,
            source,
            description,
            employment_type,
            salary
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    parameters = (
        job["job_hash"],
        job["title"],
        job.get("company"),
        job.get("location"),
        job.get("job_url"),
        job.get("source"),
        job.get("description"),
        job.get("employment_type"),
        job.get("salary"),
    )

    with get_connection() as conn:
        cursor = conn.execute(query, parameters)

        if cursor.rowcount == 0:
            return None

        return cursor.lastrowid


def get_job_by_hash(job_hash):
    """Retrieve a job using its unique hash."""

    return fetch_one(
        "SELECT * FROM jobs WHERE job_hash = ?",
        (job_hash,)
    )


def get_all_jobs():
    """Retrieve all stored jobs."""

    return fetch_all(
        "SELECT * FROM jobs ORDER BY discovered_at DESC"
    )


def update_job_last_seen(job_hash):
    """Update the timestamp when a job is seen again."""

    execute_query(
        """
        UPDATE jobs
        SET last_seen_at = CURRENT_TIMESTAMP
        WHERE job_hash = ?
        """,
        (job_hash,)
    )

def update_job_score(job_id, relevance_score, score_breakdown):
    """Update a job's relevance score and score breakdown."""

    execute_query(
        """
        UPDATE jobs
        SET relevance_score = ?,
            score_breakdown = ?
        WHERE id = ?
        """,
        (
            relevance_score,
            json.dumps(score_breakdown),
            job_id,
        ),
    )
# ==========================================================
# APPLICATION OPERATIONS
# ==========================================================

def create_application(job_id, status="pending", method=None, notes=None, user_id=None):
    """Create an application, scoped to its owner after multi-user migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "applications", user_id)
        if scoped:
            cursor = conn.execute("""
                INSERT OR IGNORE INTO applications (
                    user_id, job_id, status, application_method, notes
                ) VALUES (?, ?, ?, ?, ?)
            """, (user_id, job_id, status, method, notes))
        else:
            cursor = conn.execute("""
                INSERT OR IGNORE INTO applications (
                    job_id, status, application_method, notes
                ) VALUES (?, ?, ?, ?)
            """, (job_id, status, method, notes))
        return cursor.lastrowid if cursor.rowcount else None


def update_application_status(job_id, status, notes=None, user_id=None):
    """Update an owned application's status and record history atomically."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "applications", user_id)
        owner_sql = " AND user_id = ?" if scoped else ""
        params = (job_id, user_id) if scoped else (job_id,)
        application = conn.execute(
            f"SELECT id, status FROM applications WHERE job_id = ?{owner_sql}",
            params,
        ).fetchone()
        if application is None or application["status"] == status:
            return False
        cursor = conn.execute(
            f"""UPDATE applications SET status = ?, notes = COALESCE(?, notes),
                updated_at = CURRENT_TIMESTAMP WHERE job_id = ?{owner_sql}""",
            (status, notes, job_id, user_id) if scoped else (status, notes, job_id),
        )
        if not cursor.rowcount:
            return False
        conn.execute("""INSERT INTO application_status_history
            (application_id, previous_status, new_status, notes)
            VALUES (?, ?, ?, ?)""",
            (application["id"], application["status"], status, notes))
        return True


def get_application_by_job_id(job_id, user_id=None):
    """Retrieve an application by job ID, scoped to its owner after migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "applications", user_id)
        sql = "SELECT * FROM applications WHERE job_id = ?"
        params = (job_id,)
        if scoped:
            sql += " AND user_id = ?"
            params += (user_id,)
        return conn.execute(sql, params).fetchone()


def transition_application_status(job_id, new_status, notes=None, user_id=None):
    """Perform a validated, owner-scoped application lifecycle transition."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "applications", user_id)
        owner_sql = " AND user_id = ?" if scoped else ""
        params = (job_id, user_id) if scoped else (job_id,)
        application = conn.execute(
            f"SELECT id, status FROM applications WHERE job_id = ?{owner_sql}",
            params,
        ).fetchone()
        if application is None:
            return False
        previous_status = application["status"]
        if not is_valid_transition(previous_status, new_status):
            return False
        cursor = conn.execute(
            f"""UPDATE applications SET status = ?,
                notes = COALESCE(?, notes),
                applied_at = CASE WHEN ? = 'applied'
                    THEN COALESCE(applied_at, CURRENT_TIMESTAMP)
                    ELSE applied_at
                END,
                updated_at = CURRENT_TIMESTAMP
                WHERE id = ?{owner_sql}""",
            (
                (new_status, notes, new_status, application["id"], user_id)
                if scoped
                else (new_status, notes, new_status, application["id"])
            ),
        )
        if not cursor.rowcount:
            return False
        conn.execute("""INSERT INTO application_status_history
            (application_id, previous_status, new_status, notes)
            VALUES (?, ?, ?, ?)""",
            (application["id"], previous_status, new_status, notes))
        return True


# ==========================================================
# APPLICATION STATUS HISTORY OPERATIONS
# ==========================================================

def record_application_status_change(
    application_id, previous_status, new_status, notes=None, user_id=None,
):
    """Record history only when the application belongs to the supplied user."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "applications", user_id)
        sql = "SELECT id FROM applications WHERE id = ?"
        params = (application_id,)
        if scoped:
            sql += " AND user_id = ?"
            params += (user_id,)
        if conn.execute(sql, params).fetchone() is None:
            return None
        cur = conn.execute("""INSERT INTO application_status_history
            (application_id, previous_status, new_status, notes)
            VALUES (?, ?, ?, ?)""",
            (application_id, previous_status, new_status, notes))
        return cur.lastrowid


def get_application_status_history(application_id, user_id=None):
    """Retrieve status history for an owned application."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "applications", user_id)
        sql = """SELECT history.* FROM application_status_history AS history
            JOIN applications ON applications.id = history.application_id
            WHERE history.application_id = ?"""
        params = (application_id,)
        if scoped:
            sql += " AND applications.user_id = ?"
            params += (user_id,)
        sql += " ORDER BY history.changed_at ASC, history.id ASC"
        return conn.execute(sql, params).fetchall()


def get_all_application_status_history(user_id=None):
    """Retrieve status history, scoped to one owner after migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "applications", user_id)
        sql = """SELECT history.*, applications.job_id
            FROM application_status_history AS history
            JOIN applications ON applications.id = history.application_id"""
        params = ()
        if scoped:
            sql += " WHERE applications.user_id = ?"
            params = (user_id,)
        sql += " ORDER BY history.changed_at DESC, history.id DESC"
        return conn.execute(sql, params).fetchall()

# ==========================================================
# RUN TRACKING OPERATIONS
# ==========================================================

def start_run(user_id=None):
    """Create a user-owned run when ownership migration is available."""

    with get_connection() as conn:
        has_owner = _has_user_id_column(conn, "runs")

        if has_owner:
            if user_id is not None:
                exists = conn.execute(
                    "SELECT 1 FROM users WHERE id = ?", (user_id,)
                ).fetchone()
                if not exists:
                    raise ValueError("Unknown user_id for run creation.")

            cursor = conn.execute(
                "INSERT INTO runs (status, user_id) VALUES ('running', ?)",
                (user_id,),
            )
        else:
            if user_id is not None:
                raise RuntimeError(
                    "Run ownership migration is required for authenticated runs."
                )
            cursor = conn.execute(
                "INSERT INTO runs (status) VALUES ('running')"
            )

        return cursor.lastrowid


def finish_run(
    run_id,
    status="completed",
    jobs_scraped=0,
    jobs_filtered=0,
    jobs_scored=0,
    applications_attempted=0,
    emails_sent=0,
    error_message=None,
    user_id=None,
):
    """Finish only the run belonging to the supplied owner."""

    with get_connection() as conn:
        has_owner = _has_user_id_column(conn, "runs")

        if has_owner:
            owner_clause = " AND user_id IS ?"
            parameters = (
                status, jobs_scraped, jobs_filtered, jobs_scored,
                applications_attempted, emails_sent, error_message,
                run_id, user_id,
            )
        else:
            if user_id is not None:
                raise RuntimeError(
                    "Run ownership migration is required for authenticated runs."
                )
            owner_clause = ""
            parameters = (
                status, jobs_scraped, jobs_filtered, jobs_scored,
                applications_attempted, emails_sent, error_message,
                run_id,
            )

        conn.execute(
            """
            UPDATE runs
            SET completed_at = CURRENT_TIMESTAMP,
                status = ?,
                jobs_scraped = ?,
                jobs_filtered = ?,
                jobs_scored = ?,
                applications_attempted = ?,
                emails_sent = ?,
                error_message = ?
            WHERE id = ?
            """ + owner_clause,
            parameters,
        )


def get_latest_run(user_id=None):
    """Retrieve the latest run, optionally restricted to one owner."""

    with get_connection() as conn:
        has_owner = _has_user_id_column(conn, "runs")

        if user_id is not None and not has_owner:
            raise RuntimeError(
                "Run ownership migration is required for authenticated retrieval."
            )

        if user_id is None:
            return conn.execute(
                "SELECT * FROM runs ORDER BY id DESC LIMIT 1"
            ).fetchone()

        return conn.execute(
            """
            SELECT * FROM runs
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()


# ==========================================================
# PERSISTENT MEMORY OPERATIONS
# ==========================================================

def set_memory(key, value, user_id=None):
    """Save memory within the supplied user's namespace after migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "agent_memory", user_id)
        if scoped:
            conn.execute("""INSERT INTO agent_memory
                (user_id, memory_key, memory_value, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id, memory_key) DO UPDATE SET
                    memory_value=excluded.memory_value,
                    updated_at=CURRENT_TIMESTAMP""",
                (user_id, key, str(value)))
        else:
            conn.execute("""INSERT INTO agent_memory
                (memory_key, memory_value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(memory_key) DO UPDATE SET
                    memory_value=excluded.memory_value,
                    updated_at=CURRENT_TIMESTAMP""",
                (key, str(value)))


def get_memory(key, user_id=None):
    """Retrieve memory from one user's namespace after migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "agent_memory", user_id)
        sql = "SELECT memory_value FROM agent_memory WHERE memory_key = ?"
        params = (key,)
        if scoped:
            sql += " AND user_id = ?"
            params += (user_id,)
        row = conn.execute(sql, params).fetchone()
        return row["memory_value"] if row else None


def get_all_memory(user_id=None):
    """Retrieve memory rows belonging to one user after migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "agent_memory", user_id)
        sql = "SELECT * FROM agent_memory"
        params = ()
        if scoped:
            sql += " WHERE user_id = ?"
            params = (user_id,)
        sql += " ORDER BY updated_at DESC"
        return conn.execute(sql, params).fetchall()


def delete_memory(key, user_id=None):
    """Delete a memory key only from the supplied user's namespace."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "agent_memory", user_id)
        sql = "DELETE FROM agent_memory WHERE memory_key = ?"
        params = (key,)
        if scoped:
            sql += " AND user_id = ?"
            params += (user_id,)
        cur = conn.execute(sql, params)
        return cur.rowcount


def create_email_draft(
    contact_id, recipient_email, job_id, subject, body, email_type, user_id=None,
):
    """Create an email draft owned by the supplied user after migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "emails", user_id)

        if scoped and contact_id is not None:
            contact_scoped = _require_owner_if_migrated(
                conn, "contacts", user_id
            )
            if contact_scoped:
                contact = conn.execute(
                    "SELECT id FROM contacts WHERE id = ? AND user_id = ?",
                    (contact_id, user_id),
                ).fetchone()

                if contact is None:
                    raise ValueError(
                        "Contact does not belong to the specified user"
                    )

        if scoped:
            cur = conn.execute("""
                INSERT INTO emails
                (user_id, contact_id, recipient_email, job_id, subject, body,
                 email_type, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'draft')
            """, (
                user_id, contact_id, recipient_email, job_id,
                subject, body, email_type,
            ))
        else:
            cur = conn.execute("""
                INSERT INTO emails
                (contact_id, recipient_email, job_id, subject, body,
                 email_type, status)
                VALUES (?, ?, ?, ?, ?, ?, 'draft')
            """, (
                contact_id, recipient_email, job_id,
                subject, body, email_type,
            ))

        return cur.lastrowid


def create_drip_outreach(
    hr_contact_id, job_id, follow_up_number, subject, body, user_id=None,
):
    """Create HR outreach only for a contact owned by the supplied user."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "drip_outreach", user_id)

        if scoped:
            contact_scoped = _require_owner_if_migrated(
                conn, "hr_contacts", user_id
            )

            if contact_scoped:
                contact = conn.execute(
                    """
                    SELECT id FROM hr_contacts
                    WHERE id = ? AND user_id = ?
                    """,
                    (hr_contact_id, user_id),
                ).fetchone()

                if contact is None:
                    raise ValueError(
                        "HR contact does not belong to the specified user"
                    )

            cur = conn.execute("""
                INSERT OR IGNORE INTO drip_outreach
                (user_id, hr_contact_id, job_id, follow_up_number,
                 subject, body, status)
                VALUES (?, ?, ?, ?, ?, ?, 'draft')
            """, (
                user_id, hr_contact_id, job_id,
                follow_up_number, subject, body,
            ))
        else:
            cur = conn.execute("""
                INSERT OR IGNORE INTO drip_outreach
                (hr_contact_id, job_id, follow_up_number,
                 subject, body, status)
                VALUES (?, ?, ?, ?, ?, 'draft')
            """, (
                hr_contact_id, job_id,
                follow_up_number, subject, body,
            ))

        return cur.lastrowid if cur.rowcount else None


def upsert_daily_stats(
    stat_date,
    run_id,
    jobs_scraped,
    jobs_filtered,
    jobs_scored,
    applications_attempted,
    emails_sent,
    hr_drips_sent,
    failures,
    duration_seconds,
    eligible_jobs,
    manual_review_jobs,
    ineligible_jobs,
    intelligence_analyzed,
    average_job_fit_score,
):
    """Insert or update daily pipeline statistics."""

    return execute_query(
        """
        INSERT INTO daily_stats (
            stat_date,
            run_id,
            jobs_scraped,
            jobs_filtered,
            jobs_scored,
            applications_attempted,
            emails_sent,
            hr_drips_sent,
            failures,
            duration_seconds,
            eligible_jobs,
            manual_review_jobs,
            ineligible_jobs,
            intelligence_analyzed,
            average_job_fit_score
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(stat_date) DO UPDATE SET
            run_id = excluded.run_id,
            jobs_scraped = excluded.jobs_scraped,
            jobs_filtered = excluded.jobs_filtered,
            jobs_scored = excluded.jobs_scored,
            applications_attempted = excluded.applications_attempted,
            emails_sent = excluded.emails_sent,
            hr_drips_sent = excluded.hr_drips_sent,
            failures = excluded.failures,
            duration_seconds = excluded.duration_seconds,
            eligible_jobs = excluded.eligible_jobs,
            manual_review_jobs = excluded.manual_review_jobs,
            ineligible_jobs = excluded.ineligible_jobs,
            intelligence_analyzed = excluded.intelligence_analyzed,
            average_job_fit_score = excluded.average_job_fit_score
        """,
        (
            stat_date,
            run_id,
            jobs_scraped,
            jobs_filtered,
            jobs_scored,
            applications_attempted,
            emails_sent,
            hr_drips_sent,
            failures,
            duration_seconds,
            eligible_jobs,
            manual_review_jobs,
            ineligible_jobs,
            intelligence_analyzed,
            average_job_fit_score,
        ),
    )


def claim_email_draft(email_id, recipient_email, user_id=None):
    """Atomically claim a draft, constrained to its owner after migration."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "emails", user_id)
        owner_sql = " AND user_id = ?" if scoped else ""
        params = (recipient_email, email_id, user_id) if scoped else (recipient_email, email_id)
        cur = conn.execute(f"""UPDATE emails
            SET status='sending', recipient_email=?
            WHERE id=? AND status='draft'{owner_sql}""", params)
        return cur.rowcount == 1


def mark_email_sent(email_id, sent_at, recipient_email, user_id=None):
    """Mark an owned email as sent."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "emails", user_id)
        owner_sql = " AND user_id = ?" if scoped else ""
        params = (sent_at, recipient_email, email_id, user_id) if scoped else (sent_at, recipient_email, email_id)
        cur = conn.execute(f"""UPDATE emails
            SET status='sent', sent_at=?, recipient_email=?
            WHERE id=? AND status='sending'{owner_sql}""", params)
        return cur.rowcount


def mark_email_failed(email_id, user_id=None):
    """Mark an owned email as failed."""
    with get_connection() as conn:
        scoped = _require_owner_if_migrated(conn, "emails", user_id)
        owner_sql = " AND user_id = ?" if scoped else ""
        params = (email_id, user_id) if scoped else (email_id,)
        cur = conn.execute(f"UPDATE emails SET status='failed' WHERE id=? AND status='sending'{owner_sql}", params)
        return cur.rowcount
