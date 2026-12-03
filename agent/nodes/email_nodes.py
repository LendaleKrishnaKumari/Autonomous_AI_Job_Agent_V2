import logging

from database import db_manager

logger = logging.getLogger(__name__)


def create_application_email(job):
    """Generate a personalized application email draft."""

    title = job.get("title", "the advertised position")
    company = job.get("company") or "your organization"

    subject = f"Application for {title}"

    body = f"""Dear Hiring Team,

I am writing to express my interest in the {title} position at {company}.

I have completed my B.Tech in Electronics and Communication Engineering
and have experience working on Python, software development, and
AI/ML-related projects.

I would appreciate the opportunity to discuss how my skills and
technical background align with your requirements.

Please find my resume attached for your consideration.

Thank you for your time.

Best regards,
[Your Name]
"""

    return {
        "subject": subject,
        "body": body,
        "email_type": "application",
        "status": "draft",
    }


def find_verified_company_contact(company, user_id=None):
    """Find one verified HR contact for the specified company."""

    if not company or not company.strip():
        return None

    db_manager.require_user_scope("contacts", user_id)
    owner_clause = " AND user_id = ?" if user_id is not None else ""
    params = (company.strip(), user_id) if user_id is not None else (company.strip(),)
    return db_manager.fetch_one(
        f"""
        SELECT id, name, email, company
        FROM contacts
        WHERE verified = 1
          AND lower(trim(company)) = lower(trim(?)){owner_clause}
        ORDER BY id ASC
        LIMIT 1
        """,
        params,
    )


def draft_application_emails_node(state: dict) -> dict:
    """Create and persist application email drafts without sending them."""

    drafts = []
    errors = list(state.get("errors", []))
    warnings = list(state.get("warnings", []))

    jobs_by_hash = {
        job.get("job_hash"): job
        for job in state.get("filtered_jobs", [])
        if job.get("job_hash")
    }

    try:
        db_manager.init_db()
        user_id = state.get("user_id")
        db_manager.require_user_scope("emails", user_id)
        db_manager.require_user_scope("contacts", user_id)
        owner_kwargs = {"user_id": user_id} if user_id is not None else {}

        for application in state.get("application_results", []):
            if application.get("status") != "dry_run":
                continue

            application_route = application.get(
                "application_route",
                "manual_required",
            )

            if application_route != "manual_required":
                continue

            job_id = application.get("job_id")

            job = next(
                (
                    item for item in jobs_by_hash.values()
                    if item.get("job_hash") == application.get("job_hash")
                ),
                None,
            )

            if job is None:
                job = application.get("job", {})

            if not job_id or not job:
                errors.append(
                    f"Skipped email draft because job details were missing "
                    f"for job ID {job_id}."
                )
                continue

            try:
                owner_clause = " AND user_id = ?" if user_id is not None else ""
                existing_params = (job_id, user_id) if user_id is not None else (job_id,)
                existing = db_manager.fetch_one(
                    f"""
                    SELECT id FROM emails
                    WHERE job_id = ?
                      AND email_type = 'application'
                      AND status IN ('draft', 'sending', 'sent'){owner_clause}
                    LIMIT 1
                    """,
                    existing_params,
                )

                if existing:
                    continue

                draft = create_application_email(job)

                company = job.get("company")
                contact = find_verified_company_contact(company, user_id=user_id)

                contact_id = contact["id"] if contact else None
                recipient_email = contact["email"] if contact else None

                db_manager.create_email_draft(
                    contact_id=contact_id,
                    recipient_email=recipient_email,
                    job_id=job_id,
                    subject=draft["subject"],
                    body=draft["body"],
                    email_type=draft["email_type"],
                    **owner_kwargs,
                )

                drafts.append({
                    "job_id": job_id,
                    "contact_id": contact_id,
                    "recipient_email": recipient_email,
                    **draft,
                })

                if not contact:
                    warnings.append(
                        f"No verified HR contact found for {company or 'this company'}; "
                        f"draft for job ID {job_id} remains unlinked."
                    )

            except Exception as error:
                logger.exception(
                    "Email draft creation failed for job ID %s",
                    job_id,
                )
                errors.append(
                    f"Email draft failed for job ID {job_id}: {error}"
                )

        return {
            "email_drafts": drafts,
            "emails_sent": 0,
            "errors": errors,
            "warnings": warnings
            + ["Email sending is disabled; drafts only."],
        }

    except Exception as error:
        logger.exception("Email drafting node failed")
        errors.append(f"Email drafting failed: {error}")

        return {
            "email_drafts": [],
            "emails_sent": 0,
            "errors": errors,
            "warnings": warnings,
        }
