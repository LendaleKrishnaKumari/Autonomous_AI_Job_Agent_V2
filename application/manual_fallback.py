
"""Manual application fallback for unsupported portals."""


def create_manual_fallback(job, reason=None):
    """Create a structured manual application task."""
    job_url = job.get("job_url") or job.get("url")

    return {
        "status": "manual_required",
        "job_title": job.get("title", "Unknown"),
        "company": job.get("company", "Unknown"),
        "job_url": job_url,
        "reason": reason or "Unsupported application portal.",
        "submission_performed": False,
        "next_action": "Review the job and apply manually.",
    }
