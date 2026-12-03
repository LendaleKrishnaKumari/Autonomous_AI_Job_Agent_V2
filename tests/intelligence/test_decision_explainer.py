
import pytest

from intelligence.decision_explainer import (
    generate_decision_explanation,
)


def test_uncertain_decision_explains_missing_evidence():
    eligibility = {
        "status": "Uncertain",
        "reason": "Sponsorship information is missing.",
        "remote_status": "not_specified",
        "sponsorship_status": "sponsorship_unspecified",
        "hiring_status": "hiring_country_unspecified",
    }

    result = generate_decision_explanation(eligibility)

    assert result["status"] == "Uncertain"
    assert result["summary"]
    assert result["original_reason"] == eligibility["reason"]

    assert len(result["missing_evidence"]) >= 1
    assert len(result["recommended_actions"]) >= 1


def test_eligible_decision_preserves_status():
    eligibility = {
        "status": "Eligible",
        "reason": "Employer confirms hiring in India.",
        "remote_status": "worldwide_remote",
        "sponsorship_status": "sponsorship_unspecified",
        "hiring_status": "hiring_country_confirmed",
    }

    result = generate_decision_explanation(eligibility)

    assert result["status"] == "Eligible"
    assert "Worldwide remote work is mentioned in the job description." in result["evidence_found"]
    assert result["original_reason"] == eligibility["reason"]


def test_ineligible_decision_preserves_status():
    eligibility = {
        "status": "Ineligible",
        "reason": "Employer excludes hiring in India.",
        "remote_status": "country_restricted_remote",
        "sponsorship_status": "sponsorship_unavailable",
        "hiring_status": "hiring_country_excluded",
    }

    result = generate_decision_explanation(eligibility)

    assert result["status"] == "Ineligible"
    assert result["summary"]
    assert any(
        "sponsorship is unavailable" in item.lower()
        for item in result["evidence_found"]
    )


def test_remote_unspecified_generates_recommendation():
    eligibility = {
        "status": "Uncertain",
        "reason": "Work arrangement is unclear.",
        "remote_status": "remote_unspecified",
        "sponsorship_status": "sponsorship_available",
        "hiring_status": "hiring_country_confirmed",
    }

    result = generate_decision_explanation(eligibility)

    assert any(
        "geographic scope is unclear" in item.lower()
        for item in result["evidence_found"]
    )

    assert any(
        "work arrangement" in item.lower()
        for item in result["recommended_actions"]
    )


def test_duplicate_recommendations_are_removed():
    eligibility = {
        "status": "Uncertain",
        "reason": "Insufficient evidence.",
        "remote_status": "not_specified",
        "sponsorship_status": "sponsorship_unspecified",
        "hiring_status": "hiring_country_unspecified",
    }

    result = generate_decision_explanation(eligibility)

    actions = result["recommended_actions"]

    assert len(actions) == len(set(actions))


def test_missing_eligibility_fields_use_safe_defaults():
    result = generate_decision_explanation({})

    assert result["status"] == "Uncertain"
    assert result["summary"]
    assert isinstance(result["evidence_found"], list)
    assert isinstance(result["missing_evidence"], list)
    assert isinstance(result["recommended_actions"], list)
