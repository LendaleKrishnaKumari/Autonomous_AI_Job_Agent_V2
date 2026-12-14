"""
Job Filtering Engine
Separates pre-scoring eligibility checks from post-scoring checks.
"""

import re

from config.job_filters import (
    MINIMUM_MATCH_SCORE,
    ALLOWED_EXPERIENCE_LEVELS,
    REMOVE_DUPLICATES,
    REJECT_EMPTY_JOBS,
    BLACKLIST_KEYWORDS,
    WHITELIST_TITLE_KEYWORDS,
)


REJECT_TITLE_KEYWORDS = [
    "senior",
    "staff",
    "principal",
    "lead",
    "manager",
    "director",
    "architect",
    "head of",
    "vp",
    "vice president",
    "cto",
]

RELEVANT_TITLE_KEYWORDS = [
    "engineer",
    "developer",
    "machine learning",
    "artificial intelligence",
    "ai ",
    "data scientist",
    "software",
    "python",
]


def _requires_five_or_more_years(text):
    """Return True when an explicit minimum experience requirement is >= 5."""
    text = str(text or "").lower()

    # Explicit ranges: reject only when the lower bound is >= 5.
    range_pattern = re.compile(
        r"(?<!\d)(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*years?\b"
    )
    for match in range_pattern.finditer(text):
        if int(match.group(1)) >= 5:
            return True

    # Mask ranges below five so their upper bound is not mistaken
    # for a minimum requirement (for example, 3-5 years).
    masked_text = range_pattern.sub(
        lambda match: " " * len(match.group(0)),
        text,
    )

    # Explicit minimums and standalone requirements such as "5+ years".
    minimum_patterns = [
        r"\b(?:at least|minimum of?|min\.?|more than)\s*(\d{1,2})\s*\+?\s*years?\b",
        r"\b(\d{1,2})\s*\+\s*years?\b",
        r"\b(\d{1,2})\s+years?\s+(?:of\s+)?(?:relevant\s+)?experience\b",
        r"\bexperience\s+(?:of\s+)?(?:at least\s+)?(\d{1,2})\s*\+?\s*years?\b",
        r"\bminimum\s+experience\s*:?\s*(\d{1,2})\s*\+?\s*years?\b",
    ]

    for pattern in minimum_patterns:
        for match in re.finditer(pattern, masked_text):
            if int(match.group(1)) >= 5:
                return True

    return False


def pre_score_filter_jobs(jobs):
    """Apply eligibility checks that do not require an LLM or match score."""
    qualified_jobs = []
    seen_jobs = set()
    blacklist = [str(item).strip().lower() for item in BLACKLIST_KEYWORDS if str(item).strip()]
    whitelist = [str(item).strip().lower() for item in WHITELIST_TITLE_KEYWORDS if str(item).strip()]

    for job in jobs:
        title = str(job.get("title") or "").strip().lower()
        description = str(job.get("description") or "")
        company = str(job.get("company") or "")
        searchable_text = f"{title}\n{description}".lower()

        if REJECT_EMPTY_JOBS and (not title or not description.strip()):
            continue

        # Hard exclusions always take precedence over the whitelist.
        if any(keyword in title for keyword in REJECT_TITLE_KEYWORDS):
            continue

        if _requires_five_or_more_years(description):
            continue

        if any(keyword in searchable_text or keyword in company.lower() for keyword in blacklist):
            continue

        relevant = any(keyword in title for keyword in RELEVANT_TITLE_KEYWORDS)
        explicitly_whitelisted = any(keyword in title for keyword in whitelist)

        if not relevant and not explicitly_whitelisted:
            continue

        if REMOVE_DUPLICATES:
            job_url = job.get("job_url") or job.get("url") or ""

            if job_url:
                duplicate_key = str(job_url).strip().lower()
            else:
                duplicate_key = (
                    f"{title}|"
                    f"{company.strip().lower()}|"
                    f"{str(job.get('location') or '').strip().lower()}"
                )

            if duplicate_key in seen_jobs:
                continue

            seen_jobs.add(duplicate_key)

        qualified_jobs.append(job)

    return qualified_jobs


def filter_jobs(jobs, candidate_context=None):
    """Apply post-scoring checks, including a user's minimum score."""
    minimum_score = MINIMUM_MATCH_SCORE

    if candidate_context is not None:
        preferences = candidate_context.get("preferences", {})
        try:
            user_minimum = float(preferences.get("minimum_score") or 0)
            if user_minimum > 0:
                minimum_score = max(MINIMUM_MATCH_SCORE, user_minimum)
        except (TypeError, ValueError):
            pass

    qualified_jobs = []

    for job in jobs:
        if job.get("match_score", 0) < minimum_score:
            continue

        experience_category = (
            job.get("match_details", {})
            .get("experience", {})
            .get("experience_category", "unspecified")
        )

        normalized_experience = str(
            experience_category or "unspecified"
        ).strip().lower().replace("_", "-")

        allowed_experience = {
            str(level).strip().lower().replace("_", "-")
            for level in ALLOWED_EXPERIENCE_LEVELS
        }

        # Keep unspecified categories eligible when the scorer has
        # insufficient evidence to classify the job.
        if (
            normalized_experience != "unspecified"
            and normalized_experience not in allowed_experience
        ):
            continue

        qualified_jobs.append(job)

    return qualified_jobs
