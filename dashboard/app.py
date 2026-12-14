import json
import logging
from pathlib import Path

import threading
from threading import Thread
from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFProtect, generate_csrf
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from functools import wraps
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

from config import settings
from database import db_manager
from database import auth_manager
from intelligence.hr_contact_discovery import discover_hr_candidates
from intelligence.hr_contact_manager import verify_contact, sync_verified_contacts
from datetime import datetime

import os
import secrets

from database.restore_from_supabase import restore_database_from_supabase

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORT_DIRECTORY = PROJECT_ROOT / "reports"
# Prevent duplicate simultaneous user-triggered runs
# within this Flask process.
_ACTIVE_USER_RUNS = set()
_ACTIVE_USER_RUNS_LOCK = threading.Lock()

def restore_database_on_startup():
    """
    Restore the validated multi-user database from Supabase
    only when explicitly enabled through the environment.
    """
    restore_setting = os.getenv(
        "RESTORE_DATABASE_FROM_SUPABASE",
        "false",
    ).strip().lower()

    if restore_setting not in {"true", "false"}:
        raise RuntimeError(
            "RESTORE_DATABASE_FROM_SUPABASE must be "
            "'true' or 'false'."
        )

    if restore_setting == "false":
        logger.info(
            "Supabase database restoration is disabled."
        )
        return False

    logger.info(
        "Supabase database restoration enabled. "
        "Restoring database before application startup."
    )

    # This function downloads and validates the snapshot
    # before atomically replacing the target database.
    restore_database_from_supabase(
        database_path=settings.DATABASE_PATH
    )

    logger.info(
        "Database restoration completed successfully."
    )
    return True


# Run before Flask accepts requests or dashboard routes
# initialize or access the database.
restore_database_on_startup()

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Authentication and security configuration
# ---------------------------------------------------------------------------
_secret_key = os.getenv("FLASK_SECRET_KEY")
_is_production = (
    os.getenv("RENDER", "").lower() == "true"
    or os.getenv("FLASK_ENV", "").lower() == "production"
)
if _is_production and (not _secret_key or len(_secret_key) < 32):
    raise RuntimeError(
        "FLASK_SECRET_KEY must be configured with a strong value (at least 32 characters) in production."
    )

app.config.update(
    SECRET_KEY=_secret_key or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.getenv("SESSION_COOKIE_SECURE", "true" if _is_production else "false").lower()
        == "true"
    ),
    REMEMBER_COOKIE_HTTPONLY=True,
    REMEMBER_COOKIE_SECURE=(
        os.getenv("SESSION_COOKIE_SECURE", "true" if _is_production else "false").lower()
        == "true"
    ),
    WTF_CSRF_TIME_LIMIT=3600,
    RATELIMIT_HEADERS_ENABLED=True,
)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access the dashboard."
login_manager.init_app(app)

csrf = CSRFProtect(app)

limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
)

@login_manager.user_loader
def load_user(user_id):
    try:
        return auth_manager.get_user_by_id(user_id)
    except (ValueError, TypeError):
        return None


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def _safe_next_url(target):
    """Allow only local relative redirects after login."""
    if not target:
        return None
    from urllib.parse import urlparse
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not target.startswith("/") or target.startswith("//"):
        return None
    return target


def _has_owner_column(table):
    """Check whether a personal table has completed the ownership migration."""
    with db_manager.get_connection() as conn:
        return "user_id" in {
            row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
        }


def _personal_scope(table):
    """
    Return (scoped, user_id). Before migration, only the admin may view legacy
    personal rows; normal users fail closed rather than seeing shared records.
    """
    scoped = _has_owner_column(table)
    if not scoped and not current_user.is_admin:
        abort(503, description="Multi-user database migration is required before personal data is available.")
    return scoped, int(current_user.id)


def _personal_count(table, status=None):
    scoped, user_id = _personal_scope(table)
    clauses, params = [], []
    if scoped:
        clauses.append("user_id = ?")
        params.append(user_id)
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    row = db_manager.fetch_one(f"SELECT COUNT(*) AS total FROM {table}{where}", tuple(params))
    return row["total"] if row else 0


@app.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per hour")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("overview"))
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if password != confirm:
            flash("Passwords do not match.", "error")
        else:
            try:
                auth_manager.create_user(email, password)
                flash("Account created. Please sign in.", "success")
                return redirect(url_for("login"))
            except ValueError as exc:
                flash(str(exc), "error")
    return render_template("register.html", csrf_token=generate_csrf())


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("overview"))
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        user = auth_manager.get_user_by_email(email)
        if user and user.is_active and auth_manager.verify_user_password(user, password):
            login_user(user, remember=False, fresh=True)
            return redirect(_safe_next_url(request.args.get("next")) or url_for("overview"))
        flash("Invalid email or password.", "error")
    return render_template("login.html", csrf_token=generate_csrf())


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))




def get_count(table):
    """Count only shared tables or the current user's personal rows."""
    allowed_tables = {"jobs", "applications", "emails", "hr_contacts", "drip_outreach", "runs"}
    if table not in allowed_tables:
        raise ValueError("Unsupported table")
    if table == "jobs":
        row = db_manager.fetch_one("SELECT COUNT(*) AS total FROM jobs")
        return row["total"] if row else 0

    if table == "runs":
        if current_user.is_admin:
            row = db_manager.fetch_one(
                "SELECT COUNT(*) AS total FROM runs"
            )
        else:
            if not _has_owner_column("runs"):
                abort(503, description="Run ownership migration is required.")
            row = db_manager.fetch_one(
                "SELECT COUNT(*) AS total FROM runs WHERE user_id = ?",
                (int(current_user.id),),
            )
        return row["total"] if row else 0

    return _personal_count(table)

def get_execution_metrics(user_id=None, is_admin=False):
    """Return today's and all-time execution metrics."""

    today = datetime.now().astimezone().date().isoformat()

    if not is_admin and not _has_owner_column("runs"):
        abort(503, description="Run ownership migration is required.")

    run_scope = "" if is_admin else "WHERE user_id = ?"
    run_params = (today, today) if is_admin else (
        today, today, int(user_id)
    )

    row = db_manager.fetch_one(
        f"""
        SELECT
            COALESCE(SUM(jobs_scraped), 0) AS jobs_scraped_all_time,
            COALESCE(SUM(
                CASE
                    WHEN date(started_at) = ?
                    THEN jobs_scraped
                    ELSE 0
                END
            ), 0) AS jobs_scraped_today,

            SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END)
                AS completed_runs,

            SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END)
                AS failed_runs,

            SUM(CASE WHEN date(started_at) = ? THEN 1 ELSE 0 END)
                AS runs_today

        FROM runs
        {run_scope}
        """,
        run_params,
    )

    completed_runs = row["completed_runs"] or 0
    failed_runs = row["failed_runs"] or 0
    finished_runs = completed_runs + failed_runs

    success_rate = (
        (completed_runs / finished_runs) * 100
        if finished_runs else 0.0
    )

    scoped = _has_owner_column("applications")
    if not scoped and not is_admin:
        abort(503, description="Multi-user database migration is required before personal data is available.")
    owner_clause = " AND user_id = ?" if scoped else ""
    params = (user_id,) if scoped else ()
    submitted = db_manager.fetch_one(
        f"""
        SELECT COUNT(*) AS total
        FROM applications
        WHERE status IN ('applied','assessment','interview','offer','rejected','withdrawn')
        {owner_clause}
        """,
        params,
    )

    return {
        "jobs_scraped_today": row["jobs_scraped_today"] or 0,
        "jobs_scraped_all_time": row["jobs_scraped_all_time"] or 0,
        "runs_today": row["runs_today"] or 0,
        "completed_runs": completed_runs,
        "failed_runs": failed_runs,
        "pipeline_success_rate": f"{success_rate:.2f}%",
        "submitted_applications": submitted["total"] or 0,
    }

def get_latest_intelligence_stats():
    """Return shared intelligence statistics to administrators only."""

    defaults = {
        "eligible_jobs": 0,
        "manual_review_jobs": 0,
        "ineligible_jobs": 0,
        "intelligence_analyzed": 0,
        "average_job_fit_score": 0.0,
    }

    if current_user.is_authenticated and not current_user.is_admin:
        return defaults

    row = db_manager.fetch_one(
        """
        SELECT
            eligible_jobs,
            manual_review_jobs,
            ineligible_jobs,
            intelligence_analyzed,
            average_job_fit_score
        FROM daily_stats
        ORDER BY stat_date DESC, id DESC
        LIMIT 1
        """
    )

    if not row:
        return defaults

    return {
        key: row[key] if row[key] is not None else default
        for key, default in defaults.items()
    }


def get_latest_decision_explanations():
    """Load shared decision explanations for administrators only."""

    defaults = {
        "generated_at": None,
        "categories": {
            "eligible": {
                "label": "Eligible Jobs",
                "count": 0,
                "jobs": [],
            },
            "manual_review": {
                "label": "Jobs Requiring Manual Review",
                "count": 0,
                "jobs": [],
            },
            "ineligible": {
                "label": "Ineligible Jobs",
                "count": 0,
                "jobs": [],
            },
        },
    }

    if current_user.is_authenticated and not current_user.is_admin:
        return defaults

    try:
        if not REPORT_DIRECTORY.exists():
            return defaults

        report_files = sorted(
            REPORT_DIRECTORY.glob("daily_report_*.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

        if not report_files:
            return defaults

        with report_files[0].open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            return defaults

        categories = data.get("categories", {})
        if not isinstance(categories, dict):
            return defaults

        for key in defaults["categories"]:
            category = categories.get(key, {})

            if not isinstance(category, dict):
                continue

            jobs = category.get("jobs", [])
            if not isinstance(jobs, list):
                jobs = []

            defaults["categories"][key] = {
                "label": category.get(
                    "label",
                    defaults["categories"][key]["label"],
                ),
                "count": len(jobs),
                "jobs": [
                    job for job in jobs if isinstance(job, dict)
                ],
            }

        defaults["generated_at"] = data.get("generated_at")

        return defaults

    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        logger.exception("Could not load decision explanation report")
        return defaults


def get_recent_logs(limit=100):
    """Read recent JSON log entries, newest first."""

    log_file = settings.LOG_FILE

    if not log_file.exists():
        return []

    entries = []

    try:
        lines = log_file.read_text(
            encoding="utf-8",
            errors="replace",
        ).splitlines()

        for line in reversed(lines[-limit:]):
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                entries.append({
                    "timestamp": "",
                    "level": "INFO",
                    "logger": "legacy",
                    "message": line,
                })

    except OSError:
        logger.exception("Could not read agent log")

    return entries

@app.route("/run-agent", methods=["POST"])
@login_required
def start_user_agent_run():
    user_id = int(current_user.id)

    with _ACTIVE_USER_RUNS_LOCK:
        if user_id in _ACTIVE_USER_RUNS:
            flash("An agent run is already in progress for your account.", "warning")
            return redirect(url_for("overview"))

        _ACTIVE_USER_RUNS.add(user_id)

    def execute_run():
        try:
            from agent.runner import run_agent_for_user

            with app.app_context():
                run_agent_for_user(user_id)
        except Exception:
            logger.exception(
                "User-triggered agent run failed for user_id=%s",
                user_id,
            )
        finally:
            with _ACTIVE_USER_RUNS_LOCK:
                _ACTIVE_USER_RUNS.discard(user_id)

    try:
        worker = Thread(target=execute_run, daemon=True)
        worker.start()
    except Exception:
        with _ACTIVE_USER_RUNS_LOCK:
            _ACTIVE_USER_RUNS.discard(user_id)
        logger.exception("Could not start agent run for user_id=%s", user_id)
        flash("Could not start the agent. Please try again.", "danger")
        return redirect(url_for("overview"))

    flash(
        "Your agent run has started in dry-run mode. "
        "No applications or emails will be submitted or sent.",
        "success",
    )
    return redirect(url_for("overview"))

@app.route("/")
@login_required
def overview():
    db_manager.init_db()

    intelligence_stats = get_latest_intelligence_stats()
    decision_explanations = get_latest_decision_explanations()
    execution_metrics = get_execution_metrics(int(current_user.id), current_user.is_admin)

    metrics = {
        "jobs": get_count("jobs"),
        "applications": get_count("applications"),
        "email_drafts": _personal_count("emails", "draft"),
        "emails_sent": _personal_count("emails", "sent"),
        "hr_contacts": get_count("hr_contacts"),
        "hr_drips": get_count("drip_outreach"),
        "runs": get_count("runs"),
        "eligible_jobs": intelligence_stats["eligible_jobs"],
        "manual_review_jobs": intelligence_stats["manual_review_jobs"],
        "ineligible_jobs": intelligence_stats["ineligible_jobs"],
        "intelligence_analyzed": intelligence_stats[
            "intelligence_analyzed"
        ],
        "average_job_fit_score": (
            f"{intelligence_stats['average_job_fit_score']:.2f}"
        ),
    }

    if current_user.is_admin:
        overview_report_directory = REPORT_DIRECTORY
    else:
        overview_report_directory = (
            REPORT_DIRECTORY / "users" / str(int(current_user.id))
        )

    latest_report_files = sorted(
        overview_report_directory.glob("daily_report_*.html"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    latest_report = (
        latest_report_files[0].name
        if latest_report_files
        else None
    )

    if current_user.is_admin:
        latest_run = db_manager.get_latest_run()
    else:
        latest_run = db_manager.get_latest_run(
            user_id=int(current_user.id)
        )

    return render_template(
        "dashboard.html",
        page="overview",
        metrics=metrics,
        latest_run=dict(latest_run) if latest_run else None,
        decision_explanations=decision_explanations,
        execution_metrics=execution_metrics,
        latest_report=latest_report,
    )


@app.route("/jobs")
@login_required
def jobs():
    """Explore shared job listings with filters and the current user's status."""
    db_manager.init_db()

    app_scoped = _has_owner_column("applications")
    if not app_scoped and not current_user.is_admin:
        abort(503, description="Multi-user database migration is required before personal data is available.")

    search_term = request.args.get("q", "").strip()[:120]
    status_filter = request.args.get("status", "").strip()[:40]
    source_filter = request.args.get("source", "").strip()[:80]
    location_filter = request.args.get("location", "").strip()[:100]
    employment_filter = request.args.get("employment_type", "").strip()[:60]
    min_score_raw = request.args.get("min_score", "").strip()[:12]
    min_score = None
    if min_score_raw:
        try:
            min_score = max(0.0, min(100.0, float(min_score_raw)))
        except ValueError:
            min_score_raw = ""

    app_owner_clause = " AND a2.user_id = ?" if app_scoped else ""
    query_params = [int(current_user.id)]
    if app_scoped:
        query_params.append(int(current_user.id))
    filters = []

    if search_term:
        filters.append(
            "(j.title LIKE ? OR j.company LIKE ? OR j.location LIKE ?)"
        )
        wildcard = f"%{search_term}%"
        query_params.extend([wildcard, wildcard, wildcard])

    if source_filter:
        filters.append("j.source = ?")
        query_params.append(source_filter)

    if location_filter:
        filters.append("j.location LIKE ?")
        query_params.append(f"%{location_filter}%")

    if employment_filter:
        filters.append("j.employment_type = ?")
        query_params.append(employment_filter)

    if min_score is not None:
        filters.append("COALESCE(ujs.relevance_score, 0) >= ?")
        query_params.append(min_score)

    if status_filter == "not_applied":
        filters.append("a.status IS NULL")
    elif status_filter:
        filters.append("a.status = ?")
        query_params.append(status_filter)

    filter_sql = ("WHERE " + " AND ".join(filters)) if filters else ""

    rows = db_manager.fetch_all(
        f"""
        SELECT
            j.id, j.title, j.company, j.location, j.source,
            COALESCE(ujs.relevance_score, 0) AS relevance_score,
            j.job_url, j.discovered_at,
            j.employment_type, j.salary,
            a.status AS application_status, a.applied_at
        FROM jobs AS j
        LEFT JOIN user_job_scores AS ujs
            ON ujs.job_id = j.id AND ujs.user_id = ?
        LEFT JOIN applications AS a
            ON a.id = (
                SELECT a2.id
                FROM applications AS a2
                WHERE a2.job_id = j.id{app_owner_clause}
                ORDER BY a2.created_at DESC, a2.id DESC
                LIMIT 1
            )
        {filter_sql}
        ORDER BY COALESCE(ujs.relevance_score, 0) DESC, j.discovered_at DESC
        LIMIT 200
        """,
        tuple(query_params),
    )

    sources = db_manager.fetch_all(
        "SELECT DISTINCT source FROM jobs "
        "WHERE source IS NOT NULL AND trim(source) != '' "
        "ORDER BY source"
    )
    employment_types = db_manager.fetch_all(
        "SELECT DISTINCT employment_type FROM jobs "
        "WHERE employment_type IS NOT NULL AND trim(employment_type) != '' "
        "ORDER BY employment_type"
    )

    return render_template(
        "dashboard.html",
        page="jobs",
        rows=[dict(row) for row in rows],
        search_term=search_term,
        status_filter=status_filter,
        source_filter=source_filter,
        location_filter=location_filter,
        employment_filter=employment_filter,
        min_score_raw=min_score_raw,
        sources=[row["source"] for row in sources],
        employment_types=[row["employment_type"] for row in employment_types],
    )


@app.route("/jobs/<int:job_id>")
@login_required
def job_detail(job_id):
    """Show a single shared job and its stored scoring evidence."""
    db_manager.init_db()
    job = db_manager.fetch_one(
        """SELECT j.id, j.job_hash, j.title, j.company, j.location,
                  j.source, j.job_url, j.description, j.employment_type,
                  j.salary,
                  COALESCE(ujs.relevance_score, 0) AS relevance_score,
                  COALESCE(ujs.score_breakdown, '{}') AS score_breakdown,
                  j.discovered_at
           FROM jobs AS j
           LEFT JOIN user_job_scores AS ujs
             ON ujs.job_id = j.id AND ujs.user_id = ?
           WHERE j.id = ?""",
        (int(current_user.id), job_id),
    )
    if job is None:
        abort(404)

    app_scoped, user_id = _personal_scope("applications")
    owner_sql = " AND user_id = ?" if app_scoped else ""
    params = (job_id, user_id) if app_scoped else (job_id,)
    application = db_manager.fetch_one(
        f"SELECT id, status, created_at, updated_at, notes FROM applications "
        f"WHERE job_id = ?{owner_sql} ORDER BY id DESC LIMIT 1",
        params,
    )

    job_data = dict(job)
    try:
        breakdown = json.loads(job_data.get("score_breakdown") or "{}")
        if not isinstance(breakdown, (dict, list)):
            breakdown = {}
    except (TypeError, json.JSONDecodeError):
        breakdown = {}

    return render_template(
        "dashboard.html",
        page="job_detail",
        job=job_data,
        score_breakdown=breakdown,
        application=dict(application) if application else None,
    )


@app.route("/jobs/<int:job_id>/prepare", methods=["POST"])
@login_required
def prepare_application(job_id):
    """Create a user-owned prepared application; never submit it externally."""
    db_manager.init_db()
    if not db_manager.fetch_one("SELECT id FROM jobs WHERE id = ?", (job_id,)):
        abort(404)

    scoped, user_id = _personal_scope("applications")
    existing = db_manager.get_application_by_job_id(
        job_id,
        user_id=user_id if scoped else None,
    )
    if existing:
        flash("An application record already exists for this job.", "info")
        return redirect(url_for("job_detail", job_id=job_id))

    created_id = db_manager.create_application(
        job_id,
        status="prepared",
        method="manual_review",
        notes="Prepared for user review. No external application was submitted.",
        user_id=user_id if scoped else None,
    )
    if created_id:
        flash("Application prepared for your review. Nothing was submitted.", "success")
    else:
        flash("An application record already exists for this job.", "info")
    return redirect(url_for("job_detail", job_id=job_id))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Manage the signed-in user's resume and job-search profile."""
    db_manager.init_db()
    auth_manager.init_auth_db()
    with db_manager.get_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS user_workspace_profiles (
            user_id INTEGER PRIMARY KEY,
            full_name TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            skills TEXT DEFAULT '',
            preferred_roles TEXT DEFAULT '',
            preferred_locations TEXT DEFAULT '',
            work_mode TEXT DEFAULT 'Any',
            employment_type TEXT DEFAULT 'Any',
            minimum_score REAL DEFAULT 0,
            resume_path TEXT,
            resume_filename TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        row = conn.execute("SELECT * FROM user_workspace_profiles WHERE user_id=?", (int(current_user.id),)).fetchone()
        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()[:120]
            phone = request.form.get("phone", "").strip()[:40]
            skills = request.form.get("skills", "").strip()[:4000]
            roles = request.form.get("preferred_roles", "").strip()[:2000]
            locations = request.form.get("preferred_locations", "").strip()[:2000]
            work_mode = request.form.get("work_mode", "Any")
            employment_type = request.form.get("employment_type", "Any")
            try:
                minimum_score = max(0.0, min(100.0, float(request.form.get("minimum_score", "0"))))
            except ValueError:
                minimum_score = 0.0
            if work_mode not in {"Any", "Remote", "Hybrid", "On-site"}:
                work_mode = "Any"
            if employment_type not in {"Any", "Full-time", "Part-time", "Contract", "Internship"}:
                employment_type = "Any"
            old = dict(row) if row else {}
            resume_path = old.get("resume_path")
            resume_filename = old.get("resume_filename")
            upload = request.files.get("resume")
            if upload and upload.filename:
                safe_name = secure_filename(upload.filename)
                if not safe_name or Path(safe_name).suffix.lower() != ".pdf":
                    flash("Please upload your resume as a PDF file.", "error")
                    return redirect(url_for("profile"))
                upload.stream.seek(0, os.SEEK_END)
                size = upload.stream.tell()
                upload.stream.seek(0)
                if size > 5 * 1024 * 1024:
                    flash("Resume must be 5 MB or smaller.", "error")
                    return redirect(url_for("profile"))
                signature = upload.stream.read(5)
                upload.stream.seek(0)
                if signature != b"%PDF-":
                    flash("The selected file does not appear to be a valid PDF.", "error")
                    return redirect(url_for("profile"))
                upload_dir = PROJECT_ROOT / "data" / "user_resumes" / str(current_user.id)
                upload_dir.mkdir(parents=True, exist_ok=True)
                destination = upload_dir / "resume.pdf"
                upload.save(destination)
                resume_path = str(destination.relative_to(PROJECT_ROOT))
                resume_filename = safe_name
            conn.execute("""INSERT INTO user_workspace_profiles
                (user_id, full_name, phone, skills, preferred_roles, preferred_locations,
                 work_mode, employment_type, minimum_score, resume_path, resume_filename, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                full_name=excluded.full_name, phone=excluded.phone, skills=excluded.skills,
                preferred_roles=excluded.preferred_roles, preferred_locations=excluded.preferred_locations,
                work_mode=excluded.work_mode, employment_type=excluded.employment_type,
                minimum_score=excluded.minimum_score, resume_path=excluded.resume_path,
                resume_filename=excluded.resume_filename, updated_at=CURRENT_TIMESTAMP""",
                (int(current_user.id), full_name, phone, skills, roles, locations,
                 work_mode, employment_type, minimum_score, resume_path, resume_filename))
            flash("Your profile and job preferences have been saved.", "success")
            return redirect(url_for("profile"))
        profile_data = dict(row) if row else {}
    return render_template("dashboard.html", page="profile", profile=profile_data)


@app.route("/profile/resume")
@login_required
def download_resume():
    """Download only the current user's own uploaded resume."""
    with db_manager.get_connection() as conn:
        row = conn.execute("SELECT resume_path, resume_filename FROM user_workspace_profiles WHERE user_id=?", (int(current_user.id),)).fetchone()
    if not row or not row["resume_path"]:
        abort(404)
    path = (PROJECT_ROOT / row["resume_path"]).resolve()
    allowed_root = (PROJECT_ROOT / "data" / "user_resumes" / str(current_user.id)).resolve()
    if allowed_root not in path.parents or not path.is_file():
        abort(404)
    return send_from_directory(path.parent, path.name, as_attachment=True, download_name=row["resume_filename"] or "resume.pdf")


@app.route("/emails")
@login_required
def emails():
    db_manager.init_db()
    contacts_scoped, contacts_user_id = _personal_scope("contacts")
    contacts_where = "WHERE user_id = ?" if contacts_scoped else ""
    contacts_params = (contacts_user_id,) if contacts_scoped else ()

    sender_contacts = db_manager.fetch_all(
        f"""
        SELECT id, name, email, company, role, source, verified, created_at
        FROM contacts
        {contacts_where}
        ORDER BY created_at DESC, id DESC
        LIMIT 200
        """,
        contacts_params,
    )

    emails_scoped, user_id = _personal_scope("emails")
    email_where = "WHERE user_id = ?" if emails_scoped else ""
    email_params = (user_id,) if emails_scoped else ()
    application_emails = db_manager.fetch_all(
        f"""
        SELECT id, job_id, recipient_email, subject, body, email_type,
               status, created_at, sent_at
        FROM emails {email_where}
        ORDER BY created_at DESC LIMIT 200
        """,
        email_params,
    )

    drips_scoped, user_id = _personal_scope("drip_outreach")
    drip_where = "WHERE user_id = ?" if drips_scoped else ""
    drip_params = (user_id,) if drips_scoped else ()
    hr_emails = db_manager.fetch_all(
        f"""
        SELECT id, hr_contact_id, job_id, subject, status, created_at, sent_at
        FROM drip_outreach {drip_where}
        ORDER BY created_at DESC LIMIT 200
        """,
        drip_params,
    )

    return render_template(
        "dashboard.html",
        page="emails",
        application_emails=[
            dict(row) for row in application_emails
        ],
        hr_emails=[dict(row) for row in hr_emails],
        sender_contacts=[dict(row) for row in sender_contacts],
    )


@app.route("/applications")
@login_required
def applications():
    """Display application lifecycle records and status history."""
    db_manager.init_db()

    scoped, user_id = _personal_scope("applications")
    owner_where = "WHERE user_id = ?" if scoped else ""
    owner_params = (user_id,) if scoped else ()
    status_rows = db_manager.fetch_all(
        f"""
        SELECT status, COUNT(*) AS total
        FROM applications {owner_where}
        GROUP BY status ORDER BY status
        """,
        owner_params,
    )

    app_owner_where = "WHERE a.user_id = ?" if scoped else ""
    application_rows = db_manager.fetch_all(
        f"""
        SELECT
            a.id AS application_id,
            a.job_id,
            a.status,
            a.application_method,
            a.applied_at,
            a.confirmation_reference,
            a.notes,
            a.created_at,
            a.updated_at,
            j.title,
            j.company,
            j.location,
            j.job_url
        FROM applications AS a
        LEFT JOIN jobs AS j ON j.id = a.job_id
        {app_owner_where}
        ORDER BY a.updated_at DESC, a.id DESC
        LIMIT 200
        """,
        owner_params,
    )

    history_rows = db_manager.fetch_all(
        f"""
        SELECT
            h.id,
            h.application_id,
            a.job_id,
            j.title,
            j.company,
            h.previous_status,
            h.new_status,
            h.notes,
            h.changed_at
        FROM application_status_history AS h
        JOIN applications AS a
            ON a.id = h.application_id
        LEFT JOIN jobs AS j
            ON j.id = a.job_id
        {("WHERE a.user_id = ?" if scoped else "")}
        ORDER BY h.changed_at DESC, h.id DESC
        LIMIT 200
        """,
        owner_params,
    )

    return render_template(
        "dashboard.html",
        page="applications",
        status_counts=[dict(row) for row in status_rows],
        application_rows=[dict(row) for row in application_rows],
        history_rows=[dict(row) for row in history_rows],
    )

@app.route("/hr-contacts")
@login_required
def hr_contacts():
    """Display HR contacts belonging to the signed-in user."""
    db_manager.init_db()

    scoped, user_id = _personal_scope("hr_contacts")
    owner_where = "WHERE user_id = ?" if scoped else ""
    owner_params = (user_id,) if scoped else ()

    rows = db_manager.fetch_all(
        f"""
        SELECT id, email, company, name, role, source, verified, created_at
        FROM hr_contacts
        {owner_where}
        ORDER BY created_at DESC, id DESC
        LIMIT 200
        """,
        owner_params,
    )

    return render_template(
        "dashboard.html",
        page="hr_contacts",
        hr_contacts=[dict(row) for row in rows],
    )

@app.route("/hr-contacts/discover", methods=["POST"])
@login_required
def discover_hr_contacts():
    """Discover and register potential HR contacts for the current user."""
    db_manager.init_db()

    scoped, user_id = _personal_scope("hr_contacts")

    company = request.form.get("company", "").strip()
    domain = request.form.get("domain", "").strip()

    if not company or not domain:
        flash("Company name and domain are required.", "error")
        return redirect(url_for("hr_contacts"))

    try:
        result = discover_hr_candidates(
            company=company,
            domain=domain,
            user_id=user_id,
        )

        if not result.get("success"):
            flash(
                result.get("reason") or "HR contact discovery could not be completed.",
                "error",
            )
        else:
            registered = result.get("registered", [])
            flash(
                f"Discovery completed. {len(registered)} candidate(s) processed. "
                "All discovered contacts remain unverified.",
                "success",
            )

            if result.get("warning"):
                flash(result["warning"], "warning")

    except Exception:
        logger.exception(
            "HR contact discovery failed for user %s",
            current_user.id,
        )
        flash("An unexpected error occurred during HR contact discovery.", "error")

    return redirect(url_for("hr_contacts"))

@app.route("/hr-contacts/<int:contact_id>/verify", methods=["POST"])
@login_required
def verify_hr_contact(contact_id):
    """Verify an HR contact owned by the signed-in user."""
    db_manager.init_db()

    scoped, user_id = _personal_scope("hr_contacts")

    try:
        result = verify_contact(
            contact_id=contact_id,
            user_id=user_id,
        )

        if result.get("success"):
            flash("HR contact verified successfully.", "success")
        else:
            flash(
                result.get("reason") or "Contact verification failed.",
                "error",
            )

    except Exception:
        logger.exception(
            "HR contact verification failed for user %s",
            current_user.id,
        )
        flash("An unexpected error occurred while verifying the contact.", "error")

    return redirect(url_for("hr_contacts"))

@app.route("/hr-contacts/sync", methods=["POST"])
@login_required
def sync_hr_contacts():
    """Sync verified HR contacts into the user's sender contact list."""
    db_manager.init_db()

    _personal_scope("hr_contacts")
    user_id = int(current_user.id)
    _personal_scope("contacts")

    try:
        result = sync_verified_contacts(user_id=user_id)
        found = result.get("verified_contacts_found", 0)
        synced = result.get("new_contacts_synced", 0)

        flash(
            f"Sync completed. Verified contacts found: {found}; "
            f"new contacts added: {synced}.",
            "success",
        )

    except Exception:
        logger.exception("HR contact sync failed for user %s", current_user.id)
        flash("An unexpected error occurred while syncing HR contacts.", "error")

    return redirect(url_for("hr_contacts"))

@app.route("/analytics")
@login_required
def analytics():
    """Show analytics aggregated from runs visible to the signed-in user."""
    db_manager.init_db()

    if current_user.is_admin:
        run_scope = ""
        params = ()
    else:
        if not _has_owner_column("runs"):
            abort(503, description="Run ownership migration is required.")
        run_scope = "WHERE user_id = ?"
        params = (int(current_user.id),)

    daily_rows = db_manager.fetch_all(
        f"""
        SELECT date(started_at) AS stat_date,
               COALESCE(SUM(jobs_scraped), 0) AS jobs_scraped,
               COALESCE(SUM(jobs_filtered), 0) AS jobs_filtered,
               COALESCE(SUM(jobs_scored), 0) AS jobs_scored,
               COALESCE(SUM(applications_attempted), 0) AS applications_attempted,
               COALESCE(SUM(emails_sent), 0) AS emails_sent,
               SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failures,
               NULL AS average_job_fit_score
        FROM runs
        {run_scope}
        GROUP BY date(started_at)
        ORDER BY stat_date DESC
        LIMIT 30
        """,
        params,
    )

    totals = db_manager.fetch_one(
        f"""
        SELECT COALESCE(SUM(jobs_scraped), 0) AS jobs_scraped,
               COALESCE(SUM(jobs_scored), 0) AS jobs_scored,
               COALESCE(SUM(applications_attempted), 0) AS applications_attempted,
               COALESCE(SUM(emails_sent), 0) AS emails_sent,
               COALESCE(SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END), 0)
                   AS failures
        FROM runs
        {run_scope}
        """,
        params,
    )

    return render_template(
        "dashboard.html",
        page="analytics",
        daily_rows=[dict(row) for row in daily_rows],
        analytics_totals=dict(totals) if totals else {},
    )


@app.route("/activity")
@login_required
def activity():
    """Show only the current user's runs; admins can see all runs."""
    db_manager.init_db()

    if current_user.is_admin:
        rows = db_manager.fetch_all(
            """
            SELECT id, started_at, completed_at, status, jobs_scraped,
                   jobs_filtered, jobs_scored, applications_attempted,
                   emails_sent, error_message
            FROM runs
            ORDER BY started_at DESC, id DESC
            LIMIT 50
            """
        )
    else:
        if not _has_owner_column("runs"):
            abort(503, description="Run ownership migration is required.")

        rows = db_manager.fetch_all(
            """
            SELECT id, started_at, completed_at, status, jobs_scraped,
                   jobs_filtered, jobs_scored, applications_attempted,
                   emails_sent, error_message
            FROM runs
            WHERE user_id = ?
            ORDER BY started_at DESC, id DESC
            LIMIT 50
            """,
            (int(current_user.id),),
        )
    return render_template(
        "dashboard.html",
        page="activity",
        run_rows=[dict(row) for row in rows],
    )


@app.route("/logs")
@admin_required
def logs():
    return render_template(
        "dashboard.html",
        page="logs",
        entries=get_recent_logs(),
    )


@app.route("/reports")
@admin_required
def reports():
    REPORT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    report_files = sorted(
        REPORT_DIRECTORY.glob("daily_report_*.html"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    return render_template(
        "dashboard.html",
        page="reports",
        reports=[
            {
                "name": path.name,
                "date": path.stem.replace("daily_report_", ""),
            }
            for path in report_files
        ],
    )



@app.route("/reports/<path:filename>")
@login_required
def open_report(filename):
    """Allow users to open only their own generated daily reports."""

    if (
        filename != secure_filename(filename)
        or not filename.startswith("daily_report_")
        or not filename.endswith(".html")
    ):
        abort(404)

    if current_user.is_admin:
        report_directory = REPORT_DIRECTORY
    else:
        report_directory = (
            REPORT_DIRECTORY / "users" / str(int(current_user.id))
        )

    return send_from_directory(report_directory, filename)



@app.route("/health", methods=["GET"])
def health():
    """Public health-check endpoint."""
    return {"status": "ok"}, 200
