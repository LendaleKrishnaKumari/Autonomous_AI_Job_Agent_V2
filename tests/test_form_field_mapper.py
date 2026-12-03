from application.form_field_mapper import (
    normalize_field_name,
    map_form_field,
    map_form_fields,
)


def test_normalize_field_name():
    assert normalize_field_name(" Full_Name ") == "full name"


def test_maps_existing_candidate_email():
    profile = {
        "personal_info": {
            "email": "candidate@example.com",
        }
    }

    result = map_form_field(
        {"label": "Email Address"},
        profile,
    )

    assert result["status"] == "mapped"
    assert result["value"] == "candidate@example.com"


def test_missing_candidate_name_is_not_invented():
    profile = {
        "personal_info": {
            "name": "",
        }
    }

    result = map_form_field(
        {"label": "Full Name"},
        profile,
    )

    assert result["status"] == "missing_profile_data"
    assert result["value"] is None


def test_unknown_field_requires_manual_review():
    result = map_form_field(
        {"label": "LinkedIn Profile"},
        {"personal_info": {}},
    )

    assert result["status"] == "manual_review"


def test_multiple_field_mapping():
    profile = {
        "personal_info": {
            "name": "Test Candidate",
            "email": "candidate@example.com",
            "location": "Hyderabad",
        }
    }

    result = map_form_fields(
        [
            {"label": "Full Name"},
            {"label": "Email"},
            {"label": "Location"},
        ],
        profile,
    )

    assert result["mapped_count"] == 3
    assert result["missing_count"] == 0
    assert result["manual_review_count"] == 0
    assert result["ready_for_review"] is True
    assert result["submission_performed"] is False