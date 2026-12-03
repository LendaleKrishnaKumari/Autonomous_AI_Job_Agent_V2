
"""
Tests for application lifecycle database operations.

Covers:
- Valid status transitions
- Invalid status transitions
- Missing application handling
- Status history persistence
- Terminal status protection
- Notes preservation
"""

import uuid

import pytest

from database import db_manager


@pytest.fixture
def application_factory():
    """Create isolated application records and clean them up."""

    job_hashes = []

    def create_application(status="prepared", notes="Initial notes"):
        db_manager.init_db()

        job_hash = f"phase21_lifecycle_{uuid.uuid4().hex}"
        job_hashes.append(job_hash)

        job = {
            "job_hash": job_hash,
            "title": "Test Engineer",
            "company": "Lifecycle Test Company",
        }

        job_id = db_manager.insert_job(job)
        assert job_id is not None

        application_id = db_manager.create_application(
            job_id=job_id,
            status=status,
            method="manual",
            notes=notes,
        )

        assert application_id is not None

        return job_id, application_id

    yield create_application

    for job_hash in job_hashes:
        db_manager.execute_query(
            "DELETE FROM jobs WHERE job_hash = ?",
            (job_hash,),
        )


def test_valid_application_transition(application_factory):
    job_id, application_id = application_factory()

    result = db_manager.transition_application_status(
        job_id,
        "applied",
        "Submission confirmed",
    )

    application = db_manager.get_application_by_job_id(job_id)

    assert result is True
    assert application["status"] == "applied"


def test_invalid_application_transition_is_rejected(
    application_factory,
):
    job_id, application_id = application_factory()

    result = db_manager.transition_application_status(
        job_id,
        "interview",
    )

    application = db_manager.get_application_by_job_id(job_id)
    history = db_manager.get_application_status_history(
        application_id
    )

    assert result is False
    assert application["status"] == "prepared"
    assert len(history) == 0


def test_missing_application_transition_is_rejected():
    result = db_manager.transition_application_status(
        -999999,
        "applied",
    )

    assert result is False


def test_status_history_is_recorded(application_factory):
    job_id, application_id = application_factory()

    db_manager.transition_application_status(
        job_id,
        "applied",
        "Application submitted",
    )

    history = db_manager.get_application_status_history(
        application_id
    )

    assert len(history) == 1
    assert history[0]["previous_status"] == "prepared"
    assert history[0]["new_status"] == "applied"
    assert history[0]["notes"] == "Application submitted"


def test_multiple_transitions_preserve_history(
    application_factory,
):
    job_id, application_id = application_factory()

    first = db_manager.transition_application_status(
        job_id,
        "applied",
        "Application submitted",
    )

    second = db_manager.transition_application_status(
        job_id,
        "assessment",
        "Assessment received",
    )

    history = db_manager.get_application_status_history(
        application_id
    )

    assert first is True
    assert second is True
    assert len(history) == 2

    assert history[0]["previous_status"] == "prepared"
    assert history[0]["new_status"] == "applied"

    assert history[1]["previous_status"] == "applied"
    assert history[1]["new_status"] == "assessment"


@pytest.mark.parametrize(
    "terminal_status",
    ["offer", "rejected", "withdrawn"],
)
def test_terminal_status_prevents_further_transitions(
    application_factory,
    terminal_status,
):
    job_id, application_id = application_factory(
        status="interview"
    )

    result = db_manager.transition_application_status(
        job_id,
        terminal_status,
    )

    assert result is True

    second_result = db_manager.transition_application_status(
        job_id,
        "applied",
    )

    application = db_manager.get_application_by_job_id(job_id)
    history = db_manager.get_application_status_history(
        application_id
    )

    assert second_result is False
    assert application["status"] == terminal_status
    assert len(history) == 1


def test_existing_notes_are_preserved_when_notes_are_omitted(
    application_factory,
):
    job_id, application_id = application_factory(
        notes="Original application notes"
    )

    result = db_manager.transition_application_status(
        job_id,
        "applied",
    )

    application = db_manager.get_application_by_job_id(job_id)

    assert result is True
    assert application["notes"] == "Original application notes"


def test_all_application_history_can_be_retrieved(
    application_factory,
):
    job_id, application_id = application_factory()

    db_manager.transition_application_status(
        job_id,
        "applied",
        "Test history",
    )

    history = db_manager.get_all_application_status_history()

    matching_records = [
        record
        for record in history
        if record["application_id"] == application_id
    ]

    assert len(matching_records) == 1
    assert matching_records[0]["job_id"] == job_id


def test_applied_at_is_set_and_preserved(
    application_factory,
):
    job_id, application_id = application_factory()

    # First transition: prepared -> applied
    first_result = db_manager.transition_application_status(
        job_id,
        "applied",
        "Application submitted",
    )

    application_after_applied = (
        db_manager.get_application_by_job_id(job_id)
    )

    applied_at = application_after_applied["applied_at"]

    assert first_result is True
    assert applied_at is not None

    # Second transition: applied -> assessment
    second_result = db_manager.transition_application_status(
        job_id,
        "assessment",
        "Assessment received",
    )

    application_after_assessment = (
        db_manager.get_application_by_job_id(job_id)
    )

    assert second_result is True
    assert application_after_assessment["applied_at"] == applied_at