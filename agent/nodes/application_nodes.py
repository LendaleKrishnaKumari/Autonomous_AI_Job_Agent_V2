
import logging

from application.application_manager import (
    classify_application_route,
    prepare_application,
)
from config import settings
from database import db_manager

logger = logging.getLogger(__name__)


def apply_jobs_node(state: dict) -> dict:
    """
    Safely prepare and track applications.

    Only eligible jobs can proceed.
    Jobs requiring manual review are always rejected.
    Actual external submissions are not enabled in this version.
    """

    errors = list(state.get("errors", []))
    warnings = list(state.get("warnings", []))
    results = []
    attempted = 0

    try:
        db_manager.init_db()

        user_id = state.get("user_id")
        db_manager.require_user_scope("applications", user_id)
        owner_kwargs = {"user_id": user_id} if user_id is not None else {}
        jobs = state.get("filtered_jobs", [])

        # External applications must never happen in live mode.
        if not state.get("dry_run", True):
            return {
                "applications": [],
                "application_results": [],
                "applications_attempted": 0,
                "warnings": warnings
                + ["Live application submission is not implemented yet."],
                "errors": errors,
            }

        for job in jobs:

            # Independent eligibility safety check.
            eligibility_status = job.get("eligibility_status")

            if (
                job.get("requires_manual_review", False)
                or (
                    eligibility_status is not None
                    and eligibility_status != "Eligible"
                )
            ):
                logger.warning(
                    "Skipping non-eligible job: %s (status: %s)",
                    job.get("title", "Unknown"),
                    eligibility_status or "Manual review required",
                )

                warnings.append(
                    f"Skipped job requiring eligibility review: "
                    f"{job.get('title', 'Unknown')}"
                )
                continue

            job_hash = job.get("job_hash")

            if not job_hash:
                errors.append(
                    f"Skipped job without job_hash: "
                    f"{job.get('title', 'Unknown')}"
                )
                continue

            try:
                # Insert or retrieve the job.
                job_id = db_manager.insert_job(job)

                if job_id is None:
                    existing_job = db_manager.get_job_by_hash(job_hash)

                    if existing_job is None:
                        errors.append(
                            f"Could not retrieve existing job: {job_hash}"
                        )
                        continue

                    job_id = existing_job["id"]

                # Avoid duplicate applications.
                existing_application = (
                    db_manager.get_application_by_job_id(job_id, **owner_kwargs)
                )

                if existing_application:
                    results.append({
                        "job": job,
                        "job_id": job_id,
                        "status": "duplicate_skipped",
                    })
                    continue

                # Identify the application route.
                route = classify_application_route(job)

                preparation_result = None

                # Browser preparation is optional and feature-flagged.
                if (
                    settings.ENABLE_APPLICATION_PREPARATION
                    and route["application_route"] == "supported_portal"
                ):
                    try:
                        preparation_result = prepare_application(job)

                        if preparation_result.get("status") == "manual_required":
                            warnings.append(
                                f"Application preparation requires manual "
                                f"review for {job.get('title', 'Unknown')}: "
                                f"{preparation_result.get('reason', 'Unknown reason')}"
                            )

                        elif not preparation_result.get(
                            "ready_for_review", False
                        ):
                            warnings.append(
                                f"Application form needs additional review "
                                f"for {job.get('title', 'Unknown')}"
                            )

                    except Exception as preparation_error:
                        logger.exception(
                            "Browser preparation failed for job %s",
                            job_hash,
                        )

                        warnings.append(
                            f"Browser preparation failed for "
                            f"{job.get('title', 'Unknown')}. "
                            f"Dry-run application tracking will continue."
                        )

                        preparation_result = {
                            "status": "preparation_failed",
                            "reason": str(preparation_error),
                            "submission_performed": False,
                        }

                # Record the planned application.
                # This does not submit anything externally.
                application_id = db_manager.create_application(
                    job_id=job_id,
                    status="dry_run",
                    method="dry_run",
                    notes=(
                        "Planned application; no external submission performed. "
                        f"Route: {route['application_route']}. "
                        f"Portal: {route['portal'] or 'None'}. "
                        f"{route['reason']}"
                    ),
                    **owner_kwargs,
                )

                if application_id is not None:
                    attempted += 1

                    results.append({
                        "job_id": job_id,
                        "application_id": application_id,
                        "job_hash": job_hash,
                        "job": job,
                        "status": "dry_run",
                        "application_route": route["application_route"],
                        "portal": route["portal"],
                        "route_reason": route["reason"],
                        "submission_performed": False,
                        "preparation_result": preparation_result,
                        "preparation_attempted": preparation_result is not None,
                    })

            except Exception as error:
                logger.exception(
                    "Application processing failed for job %s",
                    job_hash,
                )
                errors.append(
                    f"Application processing failed for {job_hash}: {error}"
                )

        return {
            "applications": results,
            "application_results": results,
            "applications_attempted": attempted,
            "warnings": warnings,
            "errors": errors,
        }

    except Exception as error:
        logger.exception("Application node failed")
        errors.append(f"Application node failed: {error}")

        return {
            "applications": [],
            "application_results": [],
            "applications_attempted": 0,
            "warnings": warnings,
            "errors": errors,
        }
