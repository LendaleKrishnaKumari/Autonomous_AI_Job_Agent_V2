"""Load candidate context strictly from the requesting user's profile."""

from database import db_manager


def _parse_list(value):
    """Parse comma, semicolon, or newline-separated profile values."""
    if not value:
        return []

    if isinstance(value, list):
        parts = value
    else:
        normalized = str(value).replace(";", ",").replace("\n", ",")
        parts = normalized.split(",")

    result = []
    seen = set()

    for item in parts:
        item = str(item).strip()
        key = item.casefold()

        if item and key not in seen:
            seen.add(key)
            result.append(item)

    return result


def load_user_candidate_context(user_id):
    """Load scoring and intelligence context for exactly one user."""

    if user_id is None:
        raise ValueError("user_id is required for personalized candidate context.")

    try:
        user_id = int(user_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("user_id must be a valid integer.") from exc

    if user_id <= 0:
        raise ValueError("user_id must be a positive integer.")

    with db_manager.get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                user_id,
                full_name,
                skills,
                preferred_roles,
                preferred_locations,
                work_mode,
                employment_type,
                minimum_score
            FROM user_workspace_profiles
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

    if row is None:
        raise LookupError(
            f"No candidate profile exists for user_id={user_id}."
        )

    skills = _parse_list(row["skills"])
    roles = _parse_list(row["preferred_roles"])
    locations = _parse_list(row["preferred_locations"])

    work_mode = (row["work_mode"] or "Any").strip()
    employment_type = (row["employment_type"] or "Any").strip()

    profile = {
        "personal_info": {
            "full_name": row["full_name"] or "",
        },
        "skills": {
            "user_provided": skills,
        },
        "education": {},
        "experience": [],
        "projects": [],
        "certifications": [],
        "preferences": {
            "preferred_roles": roles,
            "preferred_locations": locations,
            "employment_types": (
                [] if employment_type.casefold() == "any"
                else [employment_type]
            ),
            "remote_preference": work_mode,
            "minimum_score": float(row["minimum_score"] or 0),
        },
    }

    return {
        "user_id": user_id,
        "profile": profile,
        "preferences": {
            "roles": roles,
            "locations": locations,
            "employment_types": profile["preferences"]["employment_types"],
            "remote_preference": work_mode,
            "minimum_score": float(row["minimum_score"] or 0),
        },
        "skills": profile["skills"],
        "unified_skills": skills,
        "education": {},
        "certifications": [],
        "experience": [],
        "projects": [],
        "work_authorization": {
            "authorized_countries": [],
            "requires_sponsorship_outside_authorized_countries": True,
        },
        "candidate_years": 0.0,
    }
