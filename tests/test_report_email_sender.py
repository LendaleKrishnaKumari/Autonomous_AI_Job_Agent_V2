
from email.message import EmailMessage

from agent import report_email_sender


def test_report_email_disabled(monkeypatch):
    monkeypatch.setattr(
        report_email_sender.settings,
        "ENABLE_REPORT_EMAIL",
        False,
    )

    result = report_email_sender.send_daily_report_email(
        "<html>Test</html>",
        run_id=1,
    )

    assert result["sent"] is False
    assert "disabled" in result["reason"].lower()


def test_report_email_rejects_empty_html(monkeypatch):
    monkeypatch.setattr(
        report_email_sender.settings,
        "ENABLE_REPORT_EMAIL",
        True,
    )

    result = report_email_sender.send_daily_report_email(
        "",
        run_id=1,
    )

    assert result["sent"] is False
    assert "empty or invalid" in result["reason"]


def test_report_email_rejects_missing_configuration(monkeypatch):
    monkeypatch.setattr(
        report_email_sender.settings,
        "ENABLE_REPORT_EMAIL",
        True,
    )
    monkeypatch.setattr(
        report_email_sender.settings,
        "EMAIL_SENDER_ADDRESS",
        "",
    )

    result = report_email_sender.send_daily_report_email(
        "<html>Test</html>",
        run_id=1,
    )

    assert result["sent"] is False
    assert "sender address" in result["reason"]


def test_report_email_sends_using_mocked_smtp(monkeypatch):
    monkeypatch.setattr(
        report_email_sender.settings,
        "ENABLE_REPORT_EMAIL",
        True,
    )
    monkeypatch.setattr(
        report_email_sender.settings,
        "EMAIL_SENDER_ADDRESS",
        "sender@example.com",
    )
    monkeypatch.setattr(
        report_email_sender.settings,
        "REPORT_RECIPIENT_EMAIL",
        "recipient@example.com",
    )
    monkeypatch.setattr(
        report_email_sender.settings,
        "GMAIL_APP_PASSWORD",
        "test-password",
    )

    captured = {}

    class MockSMTP:
        def __init__(self, host, port, context=None):
            captured["host"] = host
            captured["port"] = port

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def login(self, sender, password):
            captured["sender"] = sender
            captured["password"] = password

        def send_message(self, message):
            captured["message"] = message

    result = report_email_sender.send_daily_report_email(
        "<html><body>Daily report</body></html>",
        run_id=123,
        smtp_factory=MockSMTP,
    )

    assert result["sent"] is True
    assert result["recipient"] == "recipient@example.com"
    assert result["run_id"] == 123

    assert captured["host"] == "smtp.gmail.com"
    assert captured["port"] == 465
    assert captured["sender"] == "sender@example.com"

    message = captured["message"]
    assert isinstance(message, EmailMessage)
    assert message["To"] == "recipient@example.com"
    assert "123" in message["Subject"]
    assert message.get_body(preferencelist=("html",)) is not None


def test_report_email_handles_smtp_failure(monkeypatch):
    monkeypatch.setattr(
        report_email_sender.settings,
        "ENABLE_REPORT_EMAIL",
        True,
    )
    monkeypatch.setattr(
        report_email_sender.settings,
        "EMAIL_SENDER_ADDRESS",
        "sender@example.com",
    )
    monkeypatch.setattr(
        report_email_sender.settings,
        "REPORT_RECIPIENT_EMAIL",
        "recipient@example.com",
    )
    monkeypatch.setattr(
        report_email_sender.settings,
        "GMAIL_APP_PASSWORD",
        "test-password",
    )

    class FailingSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def login(self, sender, password):
            raise RuntimeError("Simulated SMTP failure")

    result = report_email_sender.send_daily_report_email(
        "<html>Test</html>",
        run_id=456,
        smtp_factory=FailingSMTP,
    )

    assert result["sent"] is False
    assert "Simulated SMTP failure" in result["reason"]
