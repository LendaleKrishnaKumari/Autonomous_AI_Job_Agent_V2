"""Safely map application form fields to candidate profile data."""


FIELD_ALIASES = {
    "name": {
        "name",
        "full name",
        "full_name",
        "first name",
        "first_name",
        "applicant name",
    },
    "email": {
        "email",
        "email address",
        "email_address",
    },
    "location": {
        "location",
        "city",
        "current location",
    },
}


def normalize_field_name(value):
    """Normalize a form field label or name."""
    return " ".join(
        str(value or "").strip().lower().replace("_", " ").split()
    )


def get_profile_value(profile, field_name):
    """Retrieve a candidate value without inventing missing information."""
    personal_info = profile.get("personal_info", {})

    aliases = FIELD_ALIASES.get(field_name, set())

    for key, value in personal_info.items():
        if normalize_field_name(key) in aliases:
            if isinstance(value, str) and value.strip():
                return value.strip()

    return None


def map_form_field(field, profile):
    """
    Map one form field to a known candidate profile value.

    Unknown or unavailable fields remain unfilled.
    """
    field_name = normalize_field_name(
        field.get("label")
        or field.get("name")
        or field.get("id")
    )

    matched_field = None

    for canonical_name, aliases in FIELD_ALIASES.items():
        if field_name in aliases:
            matched_field = canonical_name
            break

    if matched_field is None:
        return {
            "field": field_name,
            "value": None,
            "status": "manual_review",
            "reason": "Field is not supported by the profile mapper.",
        }

    value = get_profile_value(profile, matched_field)

    if value is None:
        return {
            "field": matched_field,
            "value": None,
            "status": "missing_profile_data",
            "reason": "Candidate profile does not contain this information.",
        }

    return {
        "field": matched_field,
        "value": value,
        "status": "mapped",
        "reason": None,
    }


def map_form_fields(fields, profile):
    """Map multiple form fields and summarize preparation readiness."""
    results = [
        map_form_field(field, profile)
        for field in fields
    ]

    return {
        "fields": results,
        "mapped_count": sum(
            item["status"] == "mapped" for item in results
        ),
        "missing_count": sum(
            item["status"] == "missing_profile_data"
            for item in results
        ),
        "manual_review_count": sum(
            item["status"] == "manual_review"
            for item in results
        ),
        "ready_for_review": all(
            item["status"] == "mapped"
            for item in results
        ),
        "submission_performed": False,
    }