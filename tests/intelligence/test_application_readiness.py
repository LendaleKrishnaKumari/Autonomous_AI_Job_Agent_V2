
from intelligence.application_strategy import (
    generate_application_strategy,
)


def test_eligible_job_uses_fit_score():
    result = generate_application_strategy(
        90,
        eligibility_status="Eligible",
    )

    assert result["decision"] == "Apply"


def test_ineligible_job_is_skipped_even_with_high_fit():
    result = generate_application_strategy(
        95,
        eligibility_status="Ineligible",
    )

    assert result["decision"] == "Skip"
    assert result["priority"] == "Low"


def test_uncertain_eligibility_requires_review():
    result = generate_application_strategy(
        95,
        eligibility_status="Uncertain",
    )

    assert result["decision"] == "Review"


def test_eligible_job_with_moderate_fit_requires_review():
    result = generate_application_strategy(
        60,
        eligibility_status="Eligible",
    )

    assert result["decision"] == "Review"


def test_eligible_job_with_low_fit_is_skipped():
    result = generate_application_strategy(
        40,
        eligibility_status="Eligible",
    )

    assert result["decision"] == "Skip"


def test_unknown_eligibility_requires_review():
    result = generate_application_strategy(
        95,
        eligibility_status="Unknown",
    )

    assert result["decision"] == "Review"


def test_existing_strategy_behavior_is_preserved():
    result = generate_application_strategy(90)

    assert result["decision"] == "Apply"
    assert result["priority"] == "Very High"
