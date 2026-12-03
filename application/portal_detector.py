
"""Identify supported job application portals."""

from urllib.parse import urlparse


SUPPORTED_PORTALS = {
    "greenhouse": (
        "boards.greenhouse.io",
        "job-boards.greenhouse.io",
    ),
    "lever": (
        "jobs.lever.co",
    ),
}


def detect_portal(job_url):
    """Return the supported portal name or None."""
    if not isinstance(job_url, str) or not job_url.strip():
        return None

    try:
        parsed = urlparse(job_url.strip())

        if parsed.scheme not in ("http", "https"):
            return None

        hostname = (parsed.hostname or "").lower().rstrip(".")

        if not hostname:
            return None

        for portal, domains in SUPPORTED_PORTALS.items():
            for domain in domains:
                if hostname == domain or hostname.endswith("." + domain):
                    return portal

        return None

    except (ValueError, TypeError):
        return None


def is_supported_portal(job_url):
    """Check whether a job URL belongs to a supported portal."""
    return detect_portal(job_url) is not None
