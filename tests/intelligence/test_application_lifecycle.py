
"""
Tests for Application Lifecycle Management.
"""

import pytest

from intelligence.application_lifecycle import (
    APPLICATION_STATUSES,
    TERMINAL_STATUSES,
    ALLOWED_TRANSITIONS,
    is_valid_transition,
)


def test_all_application_statuses_are_defined():
    assert len(APPLICATION_STATUSES) == 7

    expected = {
        "prepared",
        "applied",
        "assessment",
        "interview",
        "offer",
        "rejected",
        "withdrawn",
    }

    assert set(APPLICATION_STATUSES) == expected


def test_terminal_statuses_are_defined():
    assert set(TERMINAL_STATUSES) == {
        "offer",
        "rejected",
        "withdrawn",
    }


@pytest.mark.parametrize(
    "current_status,new_status",
    [
        ("prepared", "applied"),
        ("prepared", "withdrawn"),
        ("applied", "assessment"),
        ("applied", "interview"),
        ("applied", "offer"),
        ("applied", "rejected"),
        ("applied", "withdrawn"),
        ("assessment", "interview"),
        ("assessment", "offer"),
        ("assessment", "rejected"),
        ("assessment", "withdrawn"),
        ("interview", "offer"),
        ("interview", "rejected"),
        ("interview", "withdrawn"),
    ],
)
def test_valid_status_transitions(current_status, new_status):
    assert is_valid_transition(current_status, new_status) is True


@pytest.mark.parametrize(
    "current_status,new_status",
    [
        ("prepared", "assessment"),
        ("prepared", "interview"),
        ("prepared", "offer"),
        ("applied", "prepared"),
        ("assessment", "prepared"),
        ("assessment", "applied"),
        ("interview", "prepared"),
        ("interview", "applied"),
        ("offer", "applied"),
        ("rejected", "interview"),
        ("withdrawn", "applied"),
    ],
)
def test_invalid_status_transitions(current_status, new_status):
    assert is_valid_transition(current_status, new_status) is False


@pytest.mark.parametrize(
    "terminal_status",
    ["offer", "rejected", "withdrawn"],
)
def test_terminal_statuses_cannot_transition(terminal_status):
    assert ALLOWED_TRANSITIONS[terminal_status] == set()


def test_unknown_current_status_is_rejected():
    assert is_valid_transition("unknown", "applied") is False


def test_unknown_new_status_is_rejected():
    assert is_valid_transition("prepared", "unknown") is False


def test_same_status_transition_is_rejected():
    assert is_valid_transition("applied", "applied") is False
