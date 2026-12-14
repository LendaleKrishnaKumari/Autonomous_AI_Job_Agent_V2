
import logging
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from agent.graph import agent_graph
from agent.nodes.report_nodes import generate_daily_report
from config import settings
from config.logging_config import setup_logging
from database import db_manager, auth_manager
from agent.report_email_sender import send_daily_report_email

logger = logging.getLogger(__name__)


def _is_report_email_authorized(user_id):
    """Allow system-level legacy runs or active administrator accounts."""

    if user_id is None:
        return True

    user = auth_manager.get_user_by_id(int(user_id))
    return bool(
        user
        and user.is_active
        and user.is_admin
    )


def _resolve_scheduled_agent_user_id():
    """Return the configured admin ID when personal tables are migrated.

    Before the multi-user migration, return None to preserve legacy single-user
    operation. After migration, fail closed if the configured admin is absent
    or inactive.
    """
    with db_manager.get_connection() as conn:
        columns = {row["name"] for row in conn.execute(
            "PRAGMA table_info(applications)"
        ).fetchall()}
    if "user_id" not in columns:
        return None

    admin_email = os.getenv("ADMIN_EMAIL", "lendaleammu@gmail.com").strip().lower()
    admin = auth_manager.get_user_by_email(admin_email)
    if admin is None or not admin.is_active or not admin.is_admin:
        raise RuntimeError(
            "Scheduled agent requires an active administrator account; "
            "check ADMIN_EMAIL and the users table."
        )
    return int(admin.id)


def run_agent(dry_run=None):
    """Execute one complete LangGraph workflow."""

    setup_logging()
    settings.validate_settings()
    db_manager.init_db()

    if dry_run is None:
        dry_run = settings.DRY_RUN

    timezone = ZoneInfo(settings.TIMEZONE)
    started_at = datetime.now(timezone).isoformat()

    user_id = _resolve_scheduled_agent_user_id()
    run_id = db_manager.start_run(user_id=user_id)

    initial_state = {
        "run_id": run_id,
        "run_status": "running",
        "started_at": started_at,
        "dry_run": bool(dry_run),
        "user_id": user_id,
        "memory": {},
        "memory_summary": "",
        "raw_jobs": [],
        "filtered_jobs": [],
        "scored_jobs": [],
        "eligible_jobs": [],
        "applications": [],
        "application_results": [],
        "applications_attempted": 0,
        "email_drafts": [],
        "sent_emails": [],
        "emails_sent": 0,
        "contacts": [],
        "hr_drip_results": [],
        "hr_drips_sent": 0,
        "jobs_scraped": 0,
        "jobs_filtered": 0,
        "jobs_analyzed": 0,
        "jobs_scored": 0,
        "errors": [],
        "warnings": [],
    }

    logger.info(
        "Starting agent run_id=%s dry_run=%s",
        run_id,
        dry_run,
    )

    try:
        result = agent_graph.invoke(initial_state)

        errors = result.get("errors", [])
        status = "completed_with_errors" if errors else "completed"

        completed_at = datetime.now(timezone).isoformat()

        db_manager.finish_run(
            run_id=run_id,
            status=status,
            jobs_scraped=result.get("jobs_scraped", 0),
            jobs_filtered=result.get("jobs_filtered", 0),
            jobs_scored=result.get("jobs_scored", 0),
            applications_attempted=result.get(
                "applications_attempted", 0
            ),
            emails_sent=result.get("emails_sent", 0),
            error_message="; ".join(errors) if errors else None,
            user_id=user_id,
        )

        # Update the final state after the database run is completed.
        result["run_status"] = status
        result["completed_at"] = completed_at
        result["dry_run"] = bool(dry_run)

        # Regenerate only the HTML report, not the entire graph.
        report_path = result.get("report_path")

        if report_path:
            try:
                report_html = generate_daily_report(result)
                Path(report_path).write_text(
                    report_html,
                    encoding="utf-8",
                )
                result["report_html"] = report_html

                # Keep the report summary duration aligned with completion.
                if result.get("run_summary") is not None:
                    from agent.nodes.report_nodes import calculate_duration

                    result["run_summary"]["duration_seconds"] = (
                        calculate_duration(started_at, completed_at)
                    )

                logger.info(
                    "Final report updated with status=%s: %s",
                    status,
                    report_path,
                )

                # Send the final daily HTML report when explicitly enabled.
                try:
                    if not _is_report_email_authorized(user_id):
                        email_result = {
                            "sent": False,
                            "reason": "Report email is restricted to administrators.",
                        }
                    else:
                        email_result = send_daily_report_email(
                            html_report=report_html,
                            run_id=run_id,
                        )

                    if email_result["sent"]:
                        logger.info(
                            "Daily report email delivered to %s",
                            email_result["recipient"],
                        )
                        result["report_email_sent"] = True
                    else:
                        logger.info(
                            "Daily report email not sent: %s",
                            email_result["reason"],
                        )
                        result["report_email_sent"] = False

                except Exception as email_error:
                    logger.exception(
                        "Unexpected daily report email error for run_id=%s",
                        run_id,
                    )
                    result["report_email_sent"] = False
                    result.setdefault("warnings", []).append(
                        f"Daily report email failed: {email_error}"
                    )

            except Exception as report_error:
                logger.exception(
                    "Could not update final report for run_id=%s",
                    run_id,
                )
                result.setdefault("warnings", []).append(
                    f"Final report status update failed: {report_error}"
                )
        else:
            logger.warning(
                "No report path returned for run_id=%s",
                run_id,
            )

        logger.info(
            "Agent run completed run_id=%s status=%s",
            run_id,
            status,
        )

        return result

    except Exception as error:
        logger.exception("Agent run failed run_id=%s", run_id)

        db_manager.finish_run(
            run_id=run_id,
            status="failed",
            error_message=str(error),
            user_id=user_id,
        )

        raise


def run_agent_for_user(user_id):
    """
    Execute a dry-run workflow for one authenticated user.

    This function never sends application emails or report emails.
    """
    setup_logging()
    settings.validate_settings()
    db_manager.init_db()

    try:
        normalized_user_id = int(user_id)
    except (TypeError, ValueError):
        raise ValueError("A valid user ID is required.")

    if normalized_user_id <= 0:
        raise ValueError("A valid positive user ID is required.")

    user = auth_manager.get_user_by_id(normalized_user_id)

    if user is None or not user.is_active:
        raise PermissionError("User account is missing or inactive.")

    timezone = ZoneInfo(settings.TIMEZONE)
    started_at = datetime.now(timezone).isoformat()

    run_id = db_manager.start_run(user_id=normalized_user_id)

    initial_state = {
        "run_id": run_id,
        "run_status": "running",
        "started_at": started_at,
        "dry_run": True,
        "user_id": normalized_user_id,
        "memory": {},
        "memory_summary": "",
        "raw_jobs": [],
        "filtered_jobs": [],
        "scored_jobs": [],
        "eligible_jobs": [],
        "applications": [],
        "application_results": [],
        "applications_attempted": 0,
        "email_drafts": [],
        "sent_emails": [],
        "emails_sent": 0,
        "contacts": [],
        "hr_drip_results": [],
        "hr_drips_sent": 0,
        "jobs_scraped": 0,
        "jobs_filtered": 0,
        "jobs_analyzed": 0,
        "jobs_scored": 0,
        "errors": [],
        "warnings": [
            "User-triggered execution is dry-run only.",
            "Application email sending and report email sending are disabled.",
        ],
    }

    logger.info(
        "Starting user-owned dry run: user_id=%s run_id=%s",
        normalized_user_id,
        run_id,
    )

    try:
        result = agent_graph.invoke(initial_state)

        errors = result.get("errors", [])
        status = "completed_with_errors" if errors else "completed"
        completed_at = datetime.now(timezone).isoformat()

        db_manager.finish_run(
            run_id=run_id,
            status=status,
            jobs_scraped=result.get("jobs_scraped", 0),
            jobs_filtered=result.get("jobs_filtered", 0),
            jobs_scored=result.get("jobs_scored", 0),
            applications_attempted=result.get(
                "applications_attempted", 0
            ),
            emails_sent=0,
            error_message="; ".join(errors) if errors else None,
            user_id=normalized_user_id,
        )

        result["run_id"] = run_id
        result["user_id"] = normalized_user_id
        result["run_status"] = status
        result["started_at"] = started_at
        result["completed_at"] = completed_at
        result["dry_run"] = True
        result["emails_sent"] = 0

        report_path = result.get("report_path")

        if report_path:
            try:
                report_html = generate_daily_report(result)
                Path(report_path).write_text(
                    report_html,
                    encoding="utf-8",
                )
                result["report_html"] = report_html
            except Exception as report_error:
                logger.exception(
                    "User report update failed for run_id=%s",
                    run_id,
                )
                result.setdefault("warnings", []).append(
                    f"Final report update failed: {report_error}"
                )

        logger.info(
            "User dry run completed: user_id=%s run_id=%s status=%s",
            normalized_user_id,
            run_id,
            status,
        )

        return result

    except Exception as error:
        logger.exception(
            "User dry run failed: user_id=%s run_id=%s",
            normalized_user_id,
            run_id,
        )

        db_manager.finish_run(
            run_id=run_id,
            status="failed",
            error_message=str(error),
            user_id=normalized_user_id,
        )

        raise
