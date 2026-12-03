
"""Coordinate safe job application preparation and inspection."""

import json
from pathlib import Path

from application.portal_detector import detect_portal
from application.manual_fallback import create_manual_fallback
from application.browser_engine import browser_session
from application.greenhouse_adapter import GreenhouseAdapter
from application.lever_adapter import LeverAdapter


ADAPTERS = {
    "greenhouse": GreenhouseAdapter,
    "lever": LeverAdapter,
}


def classify_application_route(job):
    """Classify a job without opening its external URL."""
    job_url = job.get("job_url") or job.get("url")

    if not job_url:
        return {
            "application_route": "manual_required",
            "portal": None,
            "reason": "Job application URL is missing.",
        }

    portal = detect_portal(job_url)

    if portal is None:
        return {
            "application_route": "manual_required",
            "portal": None,
            "reason": "Unsupported application portal.",
        }

    return {
        "application_route": "supported_portal",
        "portal": portal,
        "reason": "Portal recognized; browser inspection not yet performed.",
    }


def load_candidate_profile():
    """Load candidate profile without inventing missing information."""
    profile_path = (
        Path(__file__).resolve().parent.parent
        / "candidate"
        / "profile.json"
    )

    if not profile_path.exists():
        return {}

    try:
        with profile_path.open("r", encoding="utf-8") as file:
            profile = json.load(file)

        return profile if isinstance(profile, dict) else {}

    except (OSError, json.JSONDecodeError):
        return {}


def prepare_application(job, headless=True, candidate_profile=None):
    """Prepare supported portal applications without submitting."""
    route = classify_application_route(job)

    if route["application_route"] == "manual_required":
        return create_manual_fallback(
            job,
            reason=route["reason"],
        )

    portal = route["portal"]
    adapter_class = ADAPTERS.get(portal)

    if adapter_class is None:
        return create_manual_fallback(
            job,
            reason="No application adapter is registered.",
        )

    if candidate_profile is None:
        candidate_profile = load_candidate_profile()

    try:
        adapter = adapter_class()

        with browser_session(headless=headless) as page:
            preparation = adapter.prepare(
                page,
                candidate_profile,
                job,
            )

        return {
            "status": "prepared",
            "portal": portal,
            "job_title": job.get("title", "Unknown"),
            "company": job.get("company", "Unknown"),
            "inspection": preparation["inspection"],
            "field_mapping": preparation["field_mapping"],
            "ready_for_review": preparation["ready_for_review"],
            "submission_performed": False,
        }

    except Exception as error:
        return create_manual_fallback(
            job,
            reason=f"Application preparation failed: {error}",
        )
