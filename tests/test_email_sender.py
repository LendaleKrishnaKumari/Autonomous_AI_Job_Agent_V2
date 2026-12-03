
from email.message import EmailMessage
from unittest.mock import MagicMock

import pytest

from config import settings
from agent import email_sender


@pytest.fixture
def configured_sender(monkeypatch, tmp_path):
    resume = tmp_path / "resume.pdf"
    resume.write_bytes(b"%PDF-mock-resume")

    monkeypatch.setattr(settings, "DRY_RUN", False)
    monkeypatch.setattr(settings, "ENABLE_EMAIL_SENDING", True)
    monkeypatch.setattr(settings, "EMAIL_SENDER_ADDRESS", "sender@example.com")
    monkeypatch.setattr(settings, "GMAIL_APP_PASSWORD", "mock-password")
    monkeypatch.setattr(settings, "MAX_EMAILS_PER_DAY", 5)
    monkeypatch.setattr(settings, "EMAIL_DELAY_SECONDS", 0)
    monkeypatch.setattr(settings, "RESUME_PATH", resume)

    return resume


@pytest.fixture
def draft_row():
    return {
        "id": 1,
        "job_id": 10,
        "subject": "Application for Python Developer",
        "body": "Please find my resume attached.",
        "email_type": "application",
        "status": "draft",
        "recipient_email": None,
        "contact_email": "hr@example.com",
        "verified": 1,
    }


class FakeSMTP:
    def __init__(self, *args, **kwargs):
        self.logged_in = False
        self.sent_message = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def login(self, sender, password):
        self.logged_in = True

    def send_message(self, message):
        self.sent_message = message


def setup_database_mocks(monkeypatch, draft):
    fetch_results = [
        draft,
        {"total": 0},
        None,
    ]

    fetch_one = MagicMock(side_effect=fetch_results)

    claim_email_draft = MagicMock(return_value=True)
    mark_email_sent = MagicMock()
    mark_email_failed = MagicMock()

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        fetch_one,
    )

    monkeypatch.setattr(
        email_sender.db_manager,
        "claim_email_draft",
        claim_email_draft,
    )

    monkeypatch.setattr(
        email_sender.db_manager,
        "mark_email_sent",
        mark_email_sent,
    )

    monkeypatch.setattr(
        email_sender.db_manager,
        "mark_email_failed",
        mark_email_failed,
    )

    return claim_email_draft, mark_email_sent, mark_email_failed


def test_dry_run_blocks_sending(monkeypatch):
    monkeypatch.setattr(settings, "DRY_RUN", True)
    monkeypatch.setattr(settings, "ENABLE_EMAIL_SENDING", True)

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "DRY_RUN" in result["reason"]


def test_disabled_email_sending_blocks_sending(monkeypatch):
    monkeypatch.setattr(settings, "DRY_RUN", False)
    monkeypatch.setattr(settings, "ENABLE_EMAIL_SENDING", False)

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "disabled" in result["reason"]


def test_unverified_contact_blocks_sending(
    configured_sender, monkeypatch, draft_row
):
    draft_row["verified"] = 0

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: draft_row,
    )

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "verified contact" in result["reason"]


def test_missing_contact_blocks_sending(
    configured_sender, monkeypatch, draft_row
):
    draft_row["contact_email"] = None
    draft_row["verified"] = 0

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: draft_row,
    )

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "verified contact" in result["reason"]


def test_successful_send_uses_mock_smtp(
    configured_sender, monkeypatch, draft_row
):
    claim_mock, sent_mock, failed_mock = setup_database_mocks(
        monkeypatch,
        draft_row,
    )

    smtp_instance = FakeSMTP()

    def smtp_factory(*args, **kwargs):
        return smtp_instance

    result = email_sender.send_draft_email(
        1,
        smtp_factory=smtp_factory,
        sleep_fn=lambda seconds: None,
    )

    assert result["sent"] is True
    assert result["recipient"] == "hr@example.com"
    assert smtp_instance.logged_in is True

    assert isinstance(smtp_instance.sent_message, EmailMessage)
    assert smtp_instance.sent_message["To"] == "hr@example.com"

    attachments = list(
        smtp_instance.sent_message.iter_attachments()
    )

    assert len(attachments) == 1
    assert attachments[0].get_filename() == "resume.pdf"

    claim_mock.assert_called_once_with(1, "hr@example.com")
    sent_mock.assert_called_once()
    failed_mock.assert_not_called()


def test_daily_limit_blocks_sending(
    configured_sender, monkeypatch, draft_row
):
    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        MagicMock(side_effect=[
            draft_row,
            {"total": settings.MAX_EMAILS_PER_DAY},
        ]),
    )

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "Daily email limit" in result["reason"]


def test_already_sent_application_is_blocked(
    configured_sender, monkeypatch, draft_row
):
    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        MagicMock(side_effect=[
            draft_row,
            {"total": 0},
            {"id": 99},
        ]),
    )

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "already sent" in result["reason"]


def test_non_draft_email_is_blocked(
    configured_sender, monkeypatch, draft_row
):
    draft_row["status"] = "sent"

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: draft_row,
    )

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "not sendable" in result["reason"]


def test_smtp_failure_marks_email_failed(
    configured_sender, monkeypatch, draft_row
):
    claim_mock, sent_mock, failed_mock = setup_database_mocks(
        monkeypatch,
        draft_row,
    )

    class FailingSMTP(FakeSMTP):
        def send_message(self, message):
            raise RuntimeError("Mock SMTP failure")

    result = email_sender.send_draft_email(
        1,
        smtp_factory=lambda *args, **kwargs: FailingSMTP(),
        sleep_fn=lambda seconds: None,
    )

    assert result["sent"] is False
    assert "Mock SMTP failure" in result["reason"]

    claim_mock.assert_called_once()
    failed_mock.assert_called_once_with(1)
    sent_mock.assert_not_called()


def test_invalid_contact_email_blocks_sending(
    configured_sender, monkeypatch, draft_row
):
    draft_row["contact_email"] = "not-an-email"

    monkeypatch.setattr(
        email_sender.db_manager,
        "fetch_one",
        lambda *args: draft_row,
    )

    result = email_sender.send_draft_email(1)

    assert result["sent"] is False
    assert "invalid email" in result["reason"]
