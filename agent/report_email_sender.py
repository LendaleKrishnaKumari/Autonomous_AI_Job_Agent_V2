
"""Send the generated daily HTML execution report by email."""

import logging
import ssl
from email.message import EmailMessage
from email.utils import parseaddr
from smtplib import SMTP_SSL

from config import settings

logger = logging.getLogger(__name__)


def _valid_email(address):
    """Validate a basic email address."""
    if not address or not isinstance(address, str):
        return False

    _, parsed = parseaddr(address.strip())
    return bool(
        parsed
        and "@" in parsed
        and "." in parsed.rsplit("@", 1)[-1]
    )


def _build_report_message(sender, recipient, subject, html_report):
    """Build a multipart email containing HTML and plain-text content."""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject

    message.set_content(
        "Your daily Autonomous AI Job Application Agent report "
        "is available in HTML format."
    )
    message.add_alternative(html_report, subtype="html")

    return message


def send_daily_report_email(
    html_report,
    run_id=None,
    smtp_factory=None,
):
    """
    Send the daily HTML report.

    Sending requires ENABLE_REPORT_EMAIL=true.
    This function does not modify recruiter email records.
    SMTP can be mocked in tests using smtp_factory.
    """

    if not settings.ENABLE_REPORT_EMAIL:
        return {
            "sent": False,
            "reason": "Daily report email sending is disabled.",
        }

    if not html_report or not isinstance(html_report, str):
        return {
            "sent": False,
            "reason": "HTML report is empty or invalid.",
        }

    sender = (settings.EMAIL_SENDER_ADDRESS or "").strip()
    recipient = (settings.REPORT_RECIPIENT_EMAIL or "").strip()
    password = (settings.GMAIL_APP_PASSWORD or "").strip()

    if not _valid_email(sender):
        return {
            "sent": False,
            "reason": "Gmail sender address is invalid or missing.",
        }

    if not _valid_email(recipient):
        return {
            "sent": False,
            "reason": "Report recipient address is invalid or missing.",
        }

    if not password:
        return {
            "sent": False,
            "reason": "Gmail app password is missing.",
        }

    subject = (
        f"Daily Job Agent Execution Report - Run {run_id}"
        if run_id is not None
        else "Daily Job Agent Execution Report"
    )

    message = _build_report_message(
        sender,
        recipient,
        subject,
        html_report,
    )

    try:
        smtp_class = smtp_factory or SMTP_SSL
        context = ssl.create_default_context()

        with smtp_class(
            "smtp.gmail.com",
            465,
            context=context,
        ) as smtp:
            smtp.login(sender, password)
            smtp.send_message(message)

        logger.info(
            "Daily report email sent successfully for run_id=%s",
            run_id,
        )

        return {
            "sent": True,
            "recipient": recipient,
            "run_id": run_id,
        }

    except Exception as error:
        logger.exception(
            "Daily report email failed for run_id=%s",
            run_id,
        )

        return {
            "sent": False,
            "reason": str(error),
        }
