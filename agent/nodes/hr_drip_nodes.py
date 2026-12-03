
import logging

from database import db_manager

logger = logging.getLogger(__name__)


def create_hr_drip_email(contact, job):
    """Create an HR follow-up email draft."""

    title = job.get("title") or "the advertised position"
    company = job.get("company") or contact.get("company") or "your organization"

    subject = f"Follow-up regarding {title} opportunity"

    body = f"""Dear {contact.get('name') or 'Hiring Team'},

I hope you are doing well.

I am following up regarding the {title} opportunity at {company}.
I would appreciate any updates you could share about the recruitment
process and the status of my application.

Thank you for your time and consideration.

Best regards,
[Your Name]
"""

    return {
        "subject": subject,
        "body": body,
        "status": "draft",
        "follow_up_number": 1,
    }


def hr_drip_node(state: dict) -> dict:
    """Prepare HR follow-up drafts without sending messages."""

    results = []
    errors = list(state.get("errors", []))
    warnings = list(state.get("warnings", []))

    try:
        db_manager.init_db()
        user_id = state.get("user_id")
        db_manager.require_user_scope("hr_contacts", user_id)
        db_manager.require_user_scope("drip_outreach", user_id)
        owner_kwargs = {"user_id": user_id} if user_id is not None else {}
        owner_clause = " AND user_id = ?" if user_id is not None else ""
        owner_params = (user_id,) if user_id is not None else ()

        contacts = [
            dict(row)
            for row in db_manager.fetch_all(
                f"""
                SELECT id, name, email, company, role, source, verified
                FROM hr_contacts
                WHERE verified = 1{owner_clause}
                """
                , owner_params
            )
        ]

        applications = state.get("application_results", [])

        for application in applications:
            # Follow-ups are only appropriate after a real application.
            if application.get("status") != "applied":
                continue

            job_id = application.get("job_id")
            job = application.get("job") or {}

            if not job_id:
                continue

            if not job:
                job = db_manager.fetch_one(
                    """
                    SELECT id, title, company, job_url
                    FROM jobs
                    WHERE id = ?
                    """,
                    (job_id,),
                )

            if not job:
                continue

            company = job.get("company")

            matching_contacts = [
                contact for contact in contacts
                if contact.get("company")
                and company
                and contact["company"].strip().lower()
                == company.strip().lower()
            ]

            for contact in matching_contacts:
                try:
                    existing = db_manager.fetch_one(
                        f"""
                        SELECT id
                        FROM drip_outreach
                        WHERE hr_contact_id = ?
                          AND job_id = ?
                          AND follow_up_number = 1{owner_clause}
                        LIMIT 1
                        """,
                        (contact["id"], job_id) + owner_params,
                    )

                    if existing:
                        continue

                    draft = create_hr_drip_email(contact, job)

                    outreach_id = db_manager.create_drip_outreach(
                        hr_contact_id=contact["id"],
                        job_id=job_id,
                        follow_up_number=draft["follow_up_number"],
                        subject=draft["subject"],
                        body=draft["body"],
                        **owner_kwargs,
                    )


                    results.append({
                        "outreach_id": outreach_id,
                        "hr_contact_id": contact["id"],
                        "job_id": job_id,
                        "email": contact["email"],
                        **draft,
                    })

                except Exception as error:
                    logger.exception(
                        "HR draft failed for contact %s",
                        contact["id"],
                    )
                    errors.append(
                        f"HR draft failed for contact "
                        f"{contact['id']}: {error}"
                    )

        if not contacts:
            warnings.append(
                "No verified HR contacts available; "
                "HR follow-up drafts were not created."
            )

        warnings.append(
            "HR outreach sending is disabled; drafts only."
        )

        return {
            "hr_drip_results": results,
            "hr_drips_sent": 0,
            "errors": errors,
            "warnings": warnings,
        }

    except Exception as error:
        logger.exception("HR drip node failed")
        errors.append(f"HR drip node failed: {error}")

        return {
            "hr_drip_results": [],
            "hr_drips_sent": 0,
            "errors": errors,
            "warnings": warnings,
        }
