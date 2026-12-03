from config import settings
from database import db_manager
from intelligence import hr_contact_manager
from agent.nodes.email_nodes import draft_application_emails_node
from agent.email_sender import send_draft_email


class FakeSMTP:
    """Mock SMTP server; never connects to Gmail."""

    def __init__(self, *args, **kwargs):
        self.message = None
        self.logged_in = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def login(self, sender, password):
        self.logged_in = True

    def send_message(self, message):
        self.message = message


def test_complete_verified_contact_email_workflow(
    tmp_path, monkeypatch
):
    # Isolate the test from the real project database.
    test_db = tmp_path / "email_workflow_test.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", test_db)
    db_manager.init_db()

    # Configure safe test-only email settings.
    resume = tmp_path / "resume.pdf"
    resume.write_bytes(b"%PDF-mock-resume")

    monkeypatch.setattr(settings, "DRY_RUN", False)
    monkeypatch.setattr(settings, "ENABLE_EMAIL_SENDING", True)
    monkeypatch.setattr(
        settings, "EMAIL_SENDER_ADDRESS", "sender@example.com"
    )
    monkeypatch.setattr(
        settings, "GMAIL_APP_PASSWORD", "mock-password"
    )
    monkeypatch.setattr(settings, "MAX_EMAILS_PER_DAY", 5)
    monkeypatch.setattr(settings, "EMAIL_DELAY_SECONDS", 0)
    monkeypatch.setattr(settings, "RESUME_PATH", resume)

    # Step 1: Register a contact. It must initially be unverified.
    registration = hr_contact_manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
        name="HR Team",
        role="Recruiter",
        source="Integration test",
    )

    assert registration["success"] is True
    assert registration["verified"] is False

    # Step 2: Explicitly verify the contact.
    verification = hr_contact_manager.verify_contact(
        registration["contact_id"]
    )
    assert verification["success"] is True

    # Step 3: Sync the verified contact into the sender registry.
    sync_result = hr_contact_manager.sync_verified_contacts()
    assert sync_result["new_contacts_synced"] == 1

    # Step 4: Insert a test job.
    job_id = db_manager.execute_query(
        """
        INSERT INTO jobs (job_hash, title, company)
        VALUES (?, ?, ?)
        """,
        (
            "integration-job-001",
            "Python Developer",
            "Example Technologies",
        ),
    )

    job = {
        "job_hash": "integration-job-001",
        "title": "Python Developer",
        "company": "Example Technologies",
    }

    # Step 5: Generate an application email draft.
    draft_result = draft_application_emails_node({
        "filtered_jobs": [job],
        "application_results": [{
            "job_id": job_id,
            "job_hash": "integration-job-001",
            "job": job,
            "status": "dry_run",
        }],
        "errors": [],
        "warnings": [],
    })

    assert len(draft_result["email_drafts"]) == 1
    assert draft_result["emails_sent"] == 0

    draft = db_manager.fetch_one(
        "SELECT * FROM emails WHERE job_id = ?",
        (job_id,),
    )

    assert draft is not None
    assert draft["status"] == "draft"
    assert draft["contact_id"] is not None
    assert draft["recipient_email"] == "hr@example.com"

    # Step 6: Send using a fake SMTP server.
    smtp = FakeSMTP()

    send_result = send_draft_email(
        draft["id"],
        smtp_factory=lambda *args, **kwargs: smtp,
        sleep_fn=lambda seconds: None,
    )

    assert send_result["sent"] is True
    assert send_result["recipient"] == "hr@example.com"
    assert smtp.logged_in is True
    assert smtp.message["To"] == "hr@example.com"

    attachments = list(smtp.message.iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "resume.pdf"

    # Step 7: Verify the final persisted status.
    final_email = db_manager.fetch_one(
        "SELECT status, recipient_email, sent_at FROM emails WHERE id = ?",
        (draft["id"],),
    )

    assert final_email["status"] == "sent"
    assert final_email["recipient_email"] == "hr@example.com"
    assert final_email["sent_at"] is not None
