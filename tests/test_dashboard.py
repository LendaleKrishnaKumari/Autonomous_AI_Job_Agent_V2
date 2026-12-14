import json
import pytest

from dashboard import app as dashboard_module
from database import db_manager
from database import auth_manager


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "dashboard_test.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", test_db)

    report_dir = tmp_path / "reports"
    report_dir.mkdir()
    monkeypatch.setattr(
        dashboard_module,
        "REPORT_DIRECTORY",
        report_dir,
    )

    log_file = tmp_path / "agent.log"
    log_file.write_text(
        '{"timestamp":"2026-11-26","level":"INFO",'
        '"logger":"test","message":"Dashboard test log"}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(
        dashboard_module.settings,
        "LOG_FILE",
        log_file,
    )

    db_manager.init_db()

    dashboard_module.app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        RATELIMIT_ENABLED=False,
    )
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_TOKEN", "test-bootstrap-token")
    try:
        auth_manager = dashboard_module.auth_manager
        admin = auth_manager.bootstrap_admin(
            "admin@example.com", "TestAdminPassword123!", "test-bootstrap-token"
        )
    except ValueError:
        admin = dashboard_module.auth_manager.get_user_by_email("admin@example.com")

    # Apply the multi-user migrations only to this fixture's temporary database.
    from database.migrate_multi_user import migrate_database as migrate_v1
    from database.migrate_user_job_scores import migrate_database as migrate_v2
    from database.migrate_run_ownership import migrate_database as migrate_v3

    migrate_v1(database_path=test_db, admin_user_id=admin.id)
    migrate_v2(database_path=test_db)
    migrate_v3(database_path=test_db)

    with dashboard_module.app.test_client() as test_client:
        with test_client.session_transaction() as sess:
            sess["_user_id"] = admin.id
            sess["_fresh"] = True
        yield test_client


def test_dashboard_overview(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Overview" in response.data


def test_dashboard_jobs(client):
    response = client.get("/jobs")
    assert response.status_code == 200
    assert b"Stored Jobs" in response.data


def test_dashboard_job_search_and_source_filters(client):
    db_manager.execute_query(
        """
        INSERT INTO jobs (job_hash, title, company, location, source, relevance_score)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("dashboard-search-1", "Python Developer", "Example AI", "Hyderabad", "RemoteOK", 8.5),
    )
    db_manager.execute_query(
        """
        INSERT INTO jobs (job_hash, title, company, location, source, relevance_score)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("dashboard-search-2", "Hardware Engineer", "Example Systems", "Pune", "Arbeitnow", 7.0),
    )

    response = client.get("/jobs?q=Python&source=RemoteOK")

    assert response.status_code == 200
    assert b"Python Developer" in response.data
    assert b"Hardware Engineer" not in response.data


def test_dashboard_analytics_page(client):
    response = client.get("/analytics")
    assert response.status_code == 200
    assert b"Analytics" in response.data
    assert b"Daily performance" in response.data


def test_dashboard_activity_page(client):
    response = client.get("/activity")
    assert response.status_code == 200
    assert b"Agent Activity" in response.data
    assert b"Recent runs" in response.data


def test_dashboard_emails(client):
    response = client.get("/emails")
    assert response.status_code == 200
    assert b"Application Email Records" in response.data


def test_dashboard_logs(client):
    response = client.get("/logs")
    assert response.status_code == 200
    assert b"Dashboard test log" in response.data


def test_dashboard_reports_empty(client):
    response = client.get("/reports")
    assert response.status_code == 200
    assert b"No daily reports generated yet" in response.data


def test_dashboard_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_dashboard_opens_existing_report(client, tmp_path, monkeypatch):
    report_dir = dashboard_module.REPORT_DIRECTORY
    report_file = report_dir / "daily_report_2026-11-26.html"
    report_file.write_text("<h1>Test report</h1>", encoding="utf-8")

    response = client.get("/reports/daily_report_2026-11-26.html")
    assert response.status_code == 200
    assert b"Test report" in response.data


def test_dashboard_rejects_unexpected_report_filename(client):
    response = client.get("/reports/unexpected.html")
    assert response.status_code == 404


def test_dashboard_displays_intelligence_metrics(client):
    db_manager.execute_query(
        """
        INSERT INTO daily_stats (
            stat_date,
            eligible_jobs,
            manual_review_jobs,
            ineligible_jobs,
            intelligence_analyzed,
            average_job_fit_score
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ("2026-11-26", 12, 3, 5, 20, 78.5),
    )

    response = client.get("/")

    assert response.status_code == 200

    # Verify intelligence metric labels.
    assert b"Eligible Jobs" in response.data
    assert b"Manual Review Jobs" in response.data
    assert b"Ineligible Jobs" in response.data
    assert b"Intelligence Analyzed" in response.data
    assert b"Average Job Fit Score" in response.data

    # Verify actual database values.
    assert b"12" in response.data
    assert b"3" in response.data
    assert b"5" in response.data
    assert b"20" in response.data
    assert b"78.50" in response.data


def test_dashboard_intelligence_metrics_default_to_zero(client):
    response = client.get("/")

    assert response.status_code == 200

    assert b"Eligible Jobs" in response.data
    assert b"Manual Review Jobs" in response.data
    assert b"Ineligible Jobs" in response.data
    assert b"Intelligence Analyzed" in response.data
    assert b"Average Job Fit Score" in response.data

    assert b"0.00" in response.data



def test_dashboard_displays_decision_explanations(
    client,
    tmp_path,
    monkeypatch,
):
    report_dir = dashboard_module.REPORT_DIRECTORY

    report_data = {
        "generated_at": "2026-11-26T20:00:00+05:30",
        "categories": {
            "eligible": {
                "label": "Eligible Jobs",
                "count": 1,
                "jobs": [
                    {
                        "title": "Python Developer",
                        "company": "ABC Technologies",
                        "location": "India",
                        "job_url": "https://example.com/job",
                        "eligibility_status": "Eligible",
                        "job_fit_score": 85,
                        "decision_explanation": {
                            "status": "Eligible",
                            "summary": "Candidate meets the requirements.",
                            "evidence_found": ["India location"],
                            "missing_evidence": [],
                            "recommended_actions": [
                                "Verify job details"
                            ],
                        },
                        "intelligence_error": None,
                    }
                ],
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

    json_path = report_dir / "daily_report_2026-11-26.json"
    json_path.write_text(
        json.dumps(report_data),
        encoding="utf-8",
    )

    response = client.get("/")

    assert response.status_code == 200
    assert b"Decision Explanations" in response.data
    assert b"Python Developer" in response.data
    assert b"ABC Technologies" in response.data
    assert b"Candidate meets the requirements." in response.data
    assert b"India location" in response.data
    assert b"Verify job details" in response.data


def test_dashboard_handles_missing_decision_explanation_file(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Decision Explanations" in response.data
    assert b"No jobs in this category." in response.data


def test_dashboard_escapes_decision_explanation_html(
    client,
    tmp_path,
):
    report_data = {
        "generated_at": "2026-11-26T20:00:00+05:30",
        "categories": {
            "eligible": {
                "label": "Eligible Jobs",
                "count": 1,
                "jobs": [
                    {
                        "title": "<script>alert('xss')</script>",
                        "company": "Test Company",
                        "location": "India",
                        "job_url": "",
                        "eligibility_status": "Eligible",
                        "job_fit_score": 80,
                        "decision_explanation": {
                            "status": "Eligible",
                            "summary": "<script>alert('xss')</script>",
                            "evidence_found": [],
                            "missing_evidence": [],
                            "recommended_actions": [],
                        },
                        "intelligence_error": None,
                    }
                ],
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

    json_path = (
        dashboard_module.REPORT_DIRECTORY
        / "daily_report_2026-11-26.json"
    )
    json_path.write_text(
        json.dumps(report_data),
        encoding="utf-8",
    )

    response = client.get("/")

    assert response.status_code == 200
    assert b"<script>alert('xss')</script>" not in response.data
    assert b"&lt;script&gt;" in response.data


from uuid import uuid4


def create_dashboard_test_job(title, company):
    """Create a test job and return its database ID."""
    job_hash = str(uuid4())

    return db_manager.insert_job({
        "job_hash": job_hash,
        "title": title,
        "company": company,
        "location": "India",
        "job_url": "https://example.com/job",
        "source": "dashboard_test",
        "description": "Test job description",
        "employment_type": "Full-time",
        "salary": None,
    })


def test_dashboard_applications_empty(client):
    response = client.get("/applications")

    assert response.status_code == 200
    assert b"Application Lifecycle Management" in response.data
    assert b"No application records found." in response.data
    assert b"No status history available." in response.data


def test_dashboard_displays_application_records(client):
    job_id = create_dashboard_test_job(
        "Python Developer",
        "ABC Technologies",
    )

    db_manager.create_application(
        job_id,
        user_id=auth_manager.get_user_by_email("admin@example.com").id,
        status="prepared",
        method="manual",
        notes="Ready for application",
    )

    response = client.get("/applications")

    assert response.status_code == 200
    assert b"Python Developer" in response.data
    assert b"ABC Technologies" in response.data
    assert b"prepared" in response.data
    assert b"manual" in response.data


def test_dashboard_displays_application_status_history(client):
    job_id = create_dashboard_test_job(
        "AI Engineer",
        "XYZ Technologies",
    )

    db_manager.create_application(
        job_id,
        user_id=auth_manager.get_user_by_email("admin@example.com").id,
        status="prepared",
        method="manual",
    )

    transitioned = db_manager.transition_application_status(
        job_id,
        "applied",
        user_id=auth_manager.get_user_by_email("admin@example.com").id,
            notes="Application status updated manually",
    )

    assert transitioned is True

    response = client.get("/applications")

    assert response.status_code == 200
    assert b"AI Engineer" in response.data
    assert b"XYZ Technologies" in response.data
    assert b"prepared" in response.data
    assert b"applied" in response.data
    assert b"Application status updated manually" in response.data


def test_dashboard_labels_dry_run_as_not_submitted(client):
    job_id = create_dashboard_test_job(
        "Python ML Engineer",
        "Test AI Company",
    )

    db_manager.create_application(
        job_id,
        user_id=auth_manager.get_user_by_email("admin@example.com").id,
        status="dry_run",
        method="dry_run",
        notes="Planned application only",
    )

    response = client.get("/applications")

    assert response.status_code == 200
    assert b"Dry Run" in response.data
    assert b"Not Submitted" in response.data
    assert b"Planned application only" not in response.data


def test_dashboard_execution_performance_metrics(client):
    from datetime import datetime, timedelta

    today = datetime.now().astimezone().date().isoformat()
    yesterday = (
        datetime.now().astimezone().date() - timedelta(days=1)
    ).isoformat()

    db_manager.execute_query(
        """
        INSERT INTO runs (
            started_at, completed_at, status, jobs_scraped
        )
        VALUES (?, ?, ?, ?)
        """,
        (f"{today} 09:00:00", f"{today} 09:05:00", "completed", 100),
    )

    db_manager.execute_query(
        """
        INSERT INTO runs (
            started_at, completed_at, status, jobs_scraped
        )
        VALUES (?, ?, ?, ?)
        """,
        (f"{yesterday} 09:00:00", f"{yesterday} 09:05:00", "failed", 50),
    )

    response = client.get("/")

    assert response.status_code == 200
    assert b"Execution Performance" in response.data
    assert b"Jobs Scraped Today" in response.data
    assert b"Jobs Scraped All Time" in response.data
    assert b"100" in response.data
    assert b"150" in response.data
    assert b"50.00%" in response.data


def test_dashboard_submitted_applications_excludes_dry_run(client):
    job_id = create_dashboard_test_job(
        "Python Developer",
        "Test Company",
    )

    db_manager.create_application(
        job_id,
        user_id=auth_manager.get_user_by_email("admin@example.com").id,
        status="dry_run",
        method="dry_run",
    )

    response = client.get("/")

    assert response.status_code == 200
    assert b"Submitted Applications" in response.data
    assert b"Excludes dry-run applications." in response.data
    assert b"0" in response.data


def test_dashboard_jobs_displays_application_columns(client):
    job_id = create_dashboard_test_job(
        "Machine Learning Engineer",
        "Test AI Company",
    )

    db_manager.create_application(
        job_id,
        user_id=auth_manager.get_user_by_email("admin@example.com").id,
        status="dry_run",
        method="dry_run",
    )

    response = client.get("/jobs")

    assert response.status_code == 200
    assert b"Application Status" in response.data
    assert b"Applied Date" in response.data
    assert b"Dry Run - Not Submitted" in response.data


def test_dashboard_embeds_latest_daily_report(client):
    report_file = (
        dashboard_module.REPORT_DIRECTORY
        / "daily_report_2026-11-30.html"
    )
    report_file.write_text(
        "<html><body><h1>Dashboard Report Test</h1></body></html>",
        encoding="utf-8",
    )

    response = client.get("/")

    assert response.status_code == 200
    assert b"Latest Daily HTML Report" in response.data
    assert b"daily_report_2026-11-30.html" in response.data
    assert b"iframe" in response.data


# ---------------------------------------------------------------------------
# Stage 4 authentication and access-control tests
# ---------------------------------------------------------------------------

def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_private_dashboard_redirects_when_logged_out(client):
    client.post("/logout")
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_registration_creates_standard_user(client):
    client.post("/logout")
    response = client.post("/register", data={
        "email": "new-user@example.com",
        "password": "LongEnoughPass123!",
        "confirm_password": "LongEnoughPass123!",
    }, follow_redirects=True)
    assert response.status_code == 200
    user = auth_manager.get_user_by_email("new-user@example.com")
    assert user is not None
    assert user.role == "user"
    assert not user.is_admin


def test_registration_rejects_short_password(client):
    client.post("/logout")
    response = client.post("/register", data={
        "email": "short@example.com",
        "password": "short",
        "confirm_password": "short",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert auth_manager.get_user_by_email("short@example.com") is None


def test_normal_user_cannot_access_admin_logs(client):
    client.post("/logout")
    auth_manager.create_user("ordinary@example.com", "OrdinaryUserPass123!")
    client.post("/login", data={
        "email": "ordinary@example.com",
        "password": "OrdinaryUserPass123!",
    })
    response = client.get("/logs")
    assert response.status_code == 403


def test_normal_user_cannot_access_admin_reports(client):
    client.post("/logout")
    auth_manager.create_user("ordinary2@example.com", "OrdinaryUserPass123!")
    client.post("/login", data={
        "email": "ordinary2@example.com",
        "password": "OrdinaryUserPass123!",
    })
    response = client.get("/reports")
    assert response.status_code == 403


def test_login_rejects_invalid_credentials(client):
    client.post("/logout")
    response = client.post("/login", data={
        "email": "admin@example.com",
        "password": "incorrect-password",
    }, follow_redirects=True)
    assert b"Invalid email or password" in response.data


def test_logout_clears_session(client):
    response = client.post("/logout", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

def test_dashboard_isolates_applications_and_history_between_users(client):
    from database import migrate_multi_user

    # Identify the existing administrator.
    admin = auth_manager.get_user_by_email("admin@example.com")

    # Create a second, ordinary user.
    user = auth_manager.create_user(
        "isolation-user@example.com",
        "IsolationUserPass123!",
    )

    # Migrate ONLY this test's temporary database.
    migration = migrate_multi_user.migrate_database(
        database_path=db_manager.DATABASE_PATH,
        admin_user_id=admin.id,
    )

    assert migration["status"] in {"migrated", "already_applied"}

    # Create separate jobs for each account.
    admin_job_id = create_dashboard_test_job(
        "Admin Private Dashboard Job",
        "Admin Test Company",
    )
    user_job_id = create_dashboard_test_job(
        "User Private Dashboard Job",
        "User Test Company",
    )

    # Create applications owned by their respective users.
    admin_app_id = db_manager.create_application(
        admin_job_id,
        status="prepared",
        user_id=admin.id,
    )

    user_app_id = db_manager.create_application(
        user_job_id,
        status="prepared",
        user_id=user.id,
    )

    # Create separate application history.
    assert db_manager.transition_application_status(
        admin_job_id,
        "applied",
        notes="Admin private history entry",
        user_id=admin.id,
    ) is True

    assert db_manager.transition_application_status(
        user_job_id,
        "applied",
        notes="User private history entry",
        user_id=user.id,
    ) is True

    # Verify administrator sees only administrator-owned records.
    with client.session_transaction() as session:
        session["_user_id"] = str(admin.id)
        session["_fresh"] = True

    admin_response = client.get("/applications")

    assert admin_response.status_code == 200
    assert b"Admin Private Dashboard Job" in admin_response.data
    assert b"User Private Dashboard Job" not in admin_response.data
    assert b"Admin private history entry" in admin_response.data
    assert b"User private history entry" not in admin_response.data

    # Verify ordinary user sees only their own records.
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True

    user_response = client.get("/applications")

    assert user_response.status_code == 200
    assert b"User Private Dashboard Job" in user_response.data
    assert b"Admin Private Dashboard Job" not in user_response.data
    assert b"User private history entry" in user_response.data
    assert b"Admin private history entry" not in user_response.data

def test_dashboard_isolates_application_emails_and_hr_outreach(client):
    from database import migrate_multi_user

    admin = auth_manager.get_user_by_email("admin@example.com")

    user = auth_manager.create_user(
        "email-isolation@example.com",
        "EmailIsolationPass123!",
    )

    # Migrate only the temporary test database.
    migration = migrate_multi_user.migrate_database(
        database_path=db_manager.DATABASE_PATH,
        admin_user_id=admin.id,
    )
    assert migration["status"] in {"migrated", "already_applied"}

    job_id = create_dashboard_test_job(
        "Email Privacy Test Job",
        "Email Test Company",
    )

    # Create separate application email drafts.
    db_manager.create_email_draft(
        None,
        "admin-recipient@example.com",
        job_id,
        "ADMIN_PRIVATE_EMAIL_MARKER",
        "Admin private email body",
        "application",
        user_id=admin.id,
    )

    db_manager.create_email_draft(
        None,
        "user-recipient@example.com",
        job_id,
        "USER_PRIVATE_EMAIL_MARKER",
        "User private email body",
        "application",
        user_id=user.id,
    )

    # Create separate HR contacts in the migrated test database.
    with db_manager.get_connection() as conn:
        admin_hr = conn.execute(
            """
            INSERT INTO hr_contacts
                (user_id, name, email, company)
            VALUES (?, ?, ?, ?)
            """,
            (admin.id, "Admin HR", "admin-hr@example.com", "Admin Company"),
        )

        user_hr = conn.execute(
            """
            INSERT INTO hr_contacts
                (user_id, name, email, company)
            VALUES (?, ?, ?, ?)
            """,
            (user.id, "User HR", "user-hr@example.com", "User Company"),
        )

        admin_hr_id = admin_hr.lastrowid
        user_hr_id = user_hr.lastrowid

    # Create separate HR outreach drafts.
    db_manager.create_drip_outreach(
        admin_hr_id,
        job_id,
        1,
        "ADMIN_PRIVATE_HR_MARKER",
        "Admin private HR message",
        user_id=admin.id,
    )

    db_manager.create_drip_outreach(
        user_hr_id,
        job_id,
        1,
        "USER_PRIVATE_HR_MARKER",
        "User private HR message",
        user_id=user.id,
    )

    # Verify administrator sees only administrator-owned records.
    with client.session_transaction() as session:
        session["_user_id"] = str(admin.id)
        session["_fresh"] = True

    admin_response = client.get("/emails")

    assert admin_response.status_code == 200
    assert b"ADMIN_PRIVATE_EMAIL_MARKER" in admin_response.data
    assert b"USER_PRIVATE_EMAIL_MARKER" not in admin_response.data
    assert b"ADMIN_PRIVATE_HR_MARKER" in admin_response.data
    assert b"USER_PRIVATE_HR_MARKER" not in admin_response.data

    # Verify ordinary user sees only user-owned records.
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True

    user_response = client.get("/emails")

    assert user_response.status_code == 200
    assert b"USER_PRIVATE_EMAIL_MARKER" in user_response.data
    assert b"ADMIN_PRIVATE_EMAIL_MARKER" not in user_response.data
    assert b"USER_PRIVATE_HR_MARKER" in user_response.data
    assert b"ADMIN_PRIVATE_HR_MARKER" not in user_response.data



def test_migration_rejects_inactive_admin(client):
    import pytest
    from database import migrate_multi_user

    admin = auth_manager.get_user_by_email("admin@example.com")
    assert admin is not None

    # Deactivate the administrator in this test's temporary database.
    with db_manager.get_connection() as conn:
        conn.execute(
            "UPDATE users SET is_active = 0 WHERE id = ?",
            (admin.id,),
        )

    # Migration must reject an inactive administrator.
    with pytest.raises(
        RuntimeError,
        match="active administrator",
    ):
        migrate_multi_user.migrate_database(
            database_path=db_manager.DATABASE_PATH,
            admin_user_id=admin.id,
        )


def _insert_detail_job():
    db_manager.execute_query(
        """INSERT INTO jobs
           (job_hash, title, company, location, source, description,
            relevance_score, score_breakdown)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            "dashboard-detail-job",
            "AI Python Engineer",
            "Example Labs",
            "Hyderabad",
            "RemoteOK",
            "Build Python services and machine-learning workflows.",
            8.7,
            json.dumps({"skills_match": 9, "experience_fit": 8}),
        ),
    )
    job_id = db_manager.fetch_one(
        "SELECT id FROM jobs WHERE job_hash = ?",
        ("dashboard-detail-job",),
    )["id"]

    admin = auth_manager.get_user_by_email("admin@example.com")
    db_manager.execute_query(
        """INSERT INTO user_job_scores
           (user_id, job_id, relevance_score, score_breakdown,
            scoring_version, scored_at)
           VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
           ON CONFLICT(user_id, job_id) DO UPDATE SET
               relevance_score = excluded.relevance_score,
               score_breakdown = excluded.score_breakdown,
               scoring_version = excluded.scoring_version,
               scored_at = CURRENT_TIMESTAMP""",
        (
            admin.id,
            job_id,
            8.7,
            json.dumps({"skills_match": 9, "experience_fit": 8}),
            "dashboard-test-v1",
        ),
    )
    return job_id


def test_job_detail_displays_description_and_score_evidence(client):
    job_id = _insert_detail_job()

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    assert b"AI Python Engineer" in response.data
    assert b"Build Python services" in response.data
    assert b"skills match" in response.data.lower()
    assert b"Prepare application for review" in response.data


def test_prepare_application_creates_review_record_only(client):
    job_id = _insert_detail_job()

    response = client.post(f"/jobs/{job_id}/prepare", follow_redirects=True)

    assert response.status_code == 200
    assert b"Application prepared for your review" in response.data
    application = db_manager.get_application_by_job_id(job_id, user_id=auth_manager.get_user_by_email("admin@example.com").id)
    assert application["status"] == "prepared"
    assert application["application_method"] == "manual_review"
    assert "No external application was submitted" in application["notes"]


def test_prepare_application_is_duplicate_safe(client):
    job_id = _insert_detail_job()

    client.post(f"/jobs/{job_id}/prepare")
    client.post(f"/jobs/{job_id}/prepare")

    rows = db_manager.fetch_all(
        "SELECT id FROM applications WHERE job_id = ?",
        (job_id,),
    )
    assert len(rows) == 1


def test_job_detail_returns_404_for_unknown_job(client):
    assert client.get("/jobs/99999999").status_code == 404


def test_prepared_application_is_owned_by_the_signed_in_user(client, monkeypatch):
    from database.migrate_multi_user import migrate_database

    job_id = _insert_detail_job()
    admin = auth_manager.get_user_by_email("admin@example.com")
    migrate_database(
        database_path=db_manager.DATABASE_PATH,
        admin_user_id=admin.id,
    )
    ordinary_user = auth_manager.create_user(
        "ordinary@example.com",
        "OrdinaryUserPassword123!",
    )

    with client.session_transaction() as session:
        session["_user_id"] = ordinary_user.id
        session["_fresh"] = True

    response = client.post(f"/jobs/{job_id}/prepare")

    assert response.status_code == 302
    assert db_manager.get_application_by_job_id(
        job_id, user_id=ordinary_user.id
    ) is not None
    assert db_manager.get_application_by_job_id(
        job_id, user_id=admin.id
    ) is None


def test_dashboard_isolates_personalized_job_scores_between_users(client):
    admin = auth_manager.get_user_by_email("admin@example.com")
    user = auth_manager.create_user(
        "score-isolation@example.com",
        "ScoreIsolationPass123!",
    )

    # Both accounts view the same shared job.
    job_id = create_dashboard_test_job(
        "Python Machine Learning Engineer",
        "Shared Score Test Company",
    )

    # Store independent scores and evidence for each account.
    db_manager.execute_query(
        """INSERT INTO user_job_scores
           (user_id, job_id, relevance_score, score_breakdown,
            scoring_version, scored_at)
           VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
        (
            admin.id,
            job_id,
            91.0,
            json.dumps({"private_evidence": "ADMIN_ONLY_EVIDENCE"}),
            "isolation-test-v1",
        ),
    )
    db_manager.execute_query(
        """INSERT INTO user_job_scores
           (user_id, job_id, relevance_score, score_breakdown,
            scoring_version, scored_at)
           VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
        (
            user.id,
            job_id,
            37.0,
            json.dumps({"private_evidence": "USER_ONLY_EVIDENCE"}),
            "isolation-test-v1",
        ),
    )

    # Administrator must see only the administrator's score.
    with client.session_transaction() as session:
        session["_user_id"] = str(admin.id)
        session["_fresh"] = True

    admin_jobs = client.get("/jobs")
    admin_detail = client.get(f"/jobs/{job_id}")

    assert admin_jobs.status_code == 200
    assert admin_detail.status_code == 200
    assert b"91.0" in admin_jobs.data
    assert b"37.0" not in admin_jobs.data
    assert b"ADMIN_ONLY_EVIDENCE" in admin_detail.data
    assert b"USER_ONLY_EVIDENCE" not in admin_detail.data

    # The second account must see only its own score and evidence.
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True

    user_jobs = client.get("/jobs")
    user_detail = client.get(f"/jobs/{job_id}")

    assert user_jobs.status_code == 200
    assert user_detail.status_code == 200
    assert b"37.0" in user_jobs.data
    assert b"91.0" not in user_jobs.data
    assert b"USER_ONLY_EVIDENCE" in user_detail.data
    assert b"ADMIN_ONLY_EVIDENCE" not in user_detail.data


def test_dashboard_analytics_isolates_runs_between_users(client):
    admin = auth_manager.get_user_by_email("admin@example.com")
    user = auth_manager.create_user(
        "analytics-isolation@example.com",
        "AnalyticsIsolationPass123!",
    )

    db_manager.execute_query(
        """
        INSERT INTO runs (
            started_at, completed_at, status, jobs_scraped,
            jobs_filtered, jobs_scored, applications_attempted,
            emails_sent, user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "2026-12-01 09:00:00", "2026-12-01 09:05:00",
            "completed", 123, 100, 80, 2, 1, admin.id,
        ),
    )
    db_manager.execute_query(
        """
        INSERT INTO runs (
            started_at, completed_at, status, jobs_scraped,
            jobs_filtered, jobs_scored, applications_attempted,
            emails_sent, user_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "2026-12-02 09:00:00", "2026-12-02 09:05:00",
            "failed", 456, 400, 300, 4, 3, user.id,
        ),
    )

    # Admin analytics retain the existing all-user view.
    with client.session_transaction() as session:
        session["_user_id"] = str(admin.id)
        session["_fresh"] = True

    admin_response = client.get("/analytics")
    assert admin_response.status_code == 200
    assert b"579" in admin_response.data

    # A standard user sees only their own run totals.
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True

    user_response = client.get("/analytics")
    assert user_response.status_code == 200
    assert b"456" in user_response.data
    assert b"579" not in user_response.data
    assert b"?" in user_response.data



def test_run_agent_uses_authenticated_user_without_executing_real_work(
    client, monkeypatch
):
    from agent import runner

    started_threads = []
    called_user_ids = []

    class FakeThread:
        def __init__(self, target, daemon=False):
            self.target = target
            self.daemon = daemon

        def start(self):
            started_threads.append(self)

    def fake_run_agent_for_user(user_id):
        called_user_ids.append(user_id)

    monkeypatch.setattr(dashboard_module, "Thread", FakeThread)
    monkeypatch.setattr(
        runner,
        "run_agent_for_user",
        fake_run_agent_for_user,
    )

    admin = auth_manager.get_user_by_email("admin@example.com")

    response = client.post(
        "/run-agent",
        data={"user_id": "999"},
    )

    assert response.status_code == 302
    assert len(started_threads) == 1
    assert started_threads[0].daemon is True

    # Execute the captured background task safely using the mocked runner.
    started_threads[0].target()

    assert called_user_ids == [int(admin.id)]



def test_run_agent_prevents_duplicate_simultaneous_runs(client, monkeypatch):
    started_threads = []

    class FakeThread:
        def __init__(self, target, daemon=False):
            self.target = target
            self.daemon = daemon

        def start(self):
            started_threads.append(self)

    monkeypatch.setattr(dashboard_module, "Thread", FakeThread)

    first_response = client.post("/run-agent")
    second_response = client.post("/run-agent")

    assert first_response.status_code == 302
    assert second_response.status_code == 302
    assert len(started_threads) == 1
