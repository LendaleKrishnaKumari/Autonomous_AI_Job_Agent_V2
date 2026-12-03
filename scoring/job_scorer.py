"""
Personalized job scoring engine.

Supports user-specific candidate preferences while retaining
the original global-preference behavior for legacy callers.
"""

import re

from config.job_preferences import SKILLS, SCORING_WEIGHTS


def _get_preferences(candidate_context):
    if not isinstance(candidate_context, dict):
        return {}

    preferences = candidate_context.get("preferences", {})
    return preferences if isinstance(preferences, dict) else {}


def _get_user_skills(candidate_context):
    if not isinstance(candidate_context, dict):
        return None

    skills = candidate_context.get("unified_skills")
    if not skills:
        skills = candidate_context.get("skills")

    if isinstance(skills, dict):
        skills = [
            skill
            for values in skills.values()
            if isinstance(values, list)
            for skill in values
        ]

    return skills if isinstance(skills, list) else None


def calculate_skills_score(job_text, skills=None):
    """Calculate skills match using supplied skills or legacy defaults."""
    if skills is None:
        skills = SKILLS

    if not job_text or not skills:
        return {
            "score": 0,
            "matched_skills": [],
            "missing_skills": list(skills or []),
            "match_percentage": 0,
        }

    text = str(job_text).lower()
    matched_skills = []
    missing_skills = []

    for skill in skills:
        if not isinstance(skill, str) or not skill.strip():
            continue

        pattern = r"(?<!\w)" + re.escape(skill.lower().strip()) + r"(?!\w)"

        if re.search(pattern, text):
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    if not matched_skills and not missing_skills:
        percentage = 0
    else:
        percentage = len(matched_skills) / (
            len(matched_skills) + len(missing_skills)
        ) * 100

    score = percentage / 100 * SCORING_WEIGHTS["skills"]

    return {
        "score": round(score, 2),
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "match_percentage": round(percentage, 2),
    }


def calculate_title_score(job_title, target_roles=None):
    """Calculate title relevance using supplied roles or legacy defaults."""
    if target_roles is None:
        from config.job_preferences import TARGET_ROLES
        target_roles = TARGET_ROLES

    if not job_title or not target_roles:
        return {"score": 0, "matched_role": None}

    normalized_title = str(job_title).lower().strip()

    for role in target_roles:
        if not isinstance(role, str):
            continue

        normalized_role = role.lower().strip()
        if normalized_role and normalized_role in normalized_title:
            return {
                "score": SCORING_WEIGHTS["title"],
                "matched_role": role,
            }

    return {"score": 0, "matched_role": None}


def calculate_experience_score(job_text, experience_level=None):
    """
    Evaluate experience compatibility.

    None preserves legacy global settings.
    An empty/unspecified level gives a neutral score rather than
    assuming the candidate is entry-level.
    """
    if experience_level is None:
        from config.job_preferences import EXPERIENCE_LEVEL
        experience_level = EXPERIENCE_LEVEL

    text = (job_text or "").lower()
    max_score = SCORING_WEIGHTS["experience"]

    entry_keywords = [
        "entry-level", "entry level", "fresher", "fresh graduate",
        "graduate", "junior", "intern", "internship",
        "0-1 year", "0-2 years", "no experience",
    ]

    senior_keywords = [
        "senior", "lead", "principal", "staff engineer",
        "manager", "5+ years", "7+ years", "10+ years",
    ]

    mid_keywords = [
        "mid-level", "mid level", "intermediate",
        "2-4 years", "3+ years", "3-5 years",
    ]

    if not experience_level or str(experience_level).lower() in (
        "unspecified", "unknown", "any"
    ):
        return {
            "score": round(max_score / 2, 2),
            "experience_category": "unspecified",
        }

    if str(experience_level).lower() == "entry-level":
        if any(keyword in text for keyword in entry_keywords):
            return {"score": max_score, "experience_category": "entry-level"}

        if any(keyword in text for keyword in senior_keywords):
            return {"score": 0, "experience_category": "senior"}

        if any(keyword in text for keyword in mid_keywords):
            return {
                "score": round(max_score / 2, 2),
                "experience_category": "mid-level",
            }

    return {
        "score": round(max_score / 2, 2),
        "experience_category": "unspecified",
    }


def calculate_remote_score(job_text, work_mode=None):
    """Evaluate work-mode compatibility."""
    text = (job_text or "").lower()
    max_score = SCORING_WEIGHTS["remote"]

    remote_keywords = [
        "fully remote", "100% remote", "remote job",
        "remote position", "work remotely", "work from anywhere",
        "distributed team", "remote",
    ]

    hybrid_keywords = [
        "hybrid", "partially remote",
        "remote and onsite", "remote and on-site",
    ]

    onsite_keywords = [
        "on-site", "onsite", "office-based",
        "office based", "in-office", "in office",
    ]

    if any(keyword in text for keyword in remote_keywords):
        detected = "remote"
    elif any(keyword in text for keyword in hybrid_keywords):
        detected = "hybrid"
    elif any(keyword in text for keyword in onsite_keywords):
        detected = "onsite"
    else:
        detected = "unspecified"

    # Legacy behavior.
    if work_mode is None:
        scores = {
            "remote": max_score,
            "hybrid": round(max_score / 2, 2),
            "onsite": 0,
            "unspecified": round(max_score / 2, 2),
        }
        return {"score": scores[detected], "work_mode": detected}

    preferred = str(work_mode).strip().lower()

    if preferred in ("any", "flexible", "no preference"):
        score = round(max_score / 2, 2)
    elif preferred in ("remote", "fully remote"):
        score = {
            "remote": max_score,
            "hybrid": round(max_score / 2, 2),
            "onsite": 0,
            "unspecified": round(max_score / 2, 2),
        }[detected]
    elif preferred in ("on-site", "onsite", "office"):
        score = {
            "remote": 0,
            "hybrid": round(max_score / 2, 2),
            "onsite": max_score,
            "unspecified": round(max_score / 2, 2),
        }[detected]
    elif preferred == "hybrid":
        score = {
            "remote": round(max_score / 2, 2),
            "hybrid": max_score,
            "onsite": round(max_score / 2, 2),
            "unspecified": round(max_score / 2, 2),
        }[detected]
    else:
        score = round(max_score / 2, 2)

    return {"score": score, "work_mode": detected}


def calculate_location_score(job_text, preferred_locations=None):
    """Evaluate location compatibility."""
    text = (job_text or "").lower()
    max_score = SCORING_WEIGHTS["location"]

    # Legacy behavior retains configured locations and India city matching.
    if preferred_locations is None:
        from config.job_preferences import PREFERRED_LOCATIONS
        preferred_locations = PREFERRED_LOCATIONS

        india_locations = [
            "india", "hyderabad", "bangalore", "bengaluru",
            "chennai", "mumbai", "pune", "delhi", "noida",
            "gurgaon", "gurugram", "kolkata", "kochi",
            "thiruvananthapuram", "ahmedabad", "jaipur",
            "visakhapatnam", "vijayawada",
        ]
    else:
        india_locations = []

    for location in preferred_locations or []:
        if not isinstance(location, str) or not location.strip():
            continue

        if location.strip().lower() in text:
            return {"score": max_score, "location_category": "preferred"}

    if any(location in text for location in india_locations):
        return {"score": max_score, "location_category": "preferred"}

    if any(keyword in text for keyword in (
        "location:", "based in", "office in", "onsite in",
        "on-site in", "work from", "relocation to",
    )):
        return {"score": 0, "location_category": "other"}

    return {
        "score": round(max_score / 2, 2),
        "location_category": "unspecified",
    }


def calculate_job_score(
    job_title,
    job_description="",
    location="",
    candidate_context=None,
):
    """Calculate a 100-point job match score."""
    combined_text = (
        f"{job_title or ''} {job_description or ''} {location or ''}"
    )

    if candidate_context is None:
        skills = None
        roles = None
        experience_level = None
        work_mode = None
        preferred_locations = None
    else:
        preferences = _get_preferences(candidate_context)
        skills = _get_user_skills(candidate_context)
        roles = preferences.get("roles") or []
        experience_level = preferences.get("experience_level") or "unspecified"
        work_mode = preferences.get("remote_preference") or preferences.get(
            "work_mode"
        ) or "any"
        preferred_locations = preferences.get("locations") or []

    skills_result = calculate_skills_score(combined_text, skills)
    title_result = calculate_title_score(job_title or "", roles)
    experience_result = calculate_experience_score(
        combined_text, experience_level
    )
    remote_result = calculate_remote_score(combined_text, work_mode)
    location_result = calculate_location_score(
        combined_text, preferred_locations
    )

    total_score = (
        skills_result["score"]
        + title_result["score"]
        + experience_result["score"]
        + remote_result["score"]
        + location_result["score"]
    )

    return {
        "total_score": round(total_score, 2),
        "max_score": 100,
        "breakdown": {
            "skills": skills_result,
            "title": title_result,
            "experience": experience_result,
            "remote": remote_result,
            "location": location_result,
        },
    }
