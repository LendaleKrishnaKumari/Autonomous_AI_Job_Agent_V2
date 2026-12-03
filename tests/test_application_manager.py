
from unittest.mock import MagicMock, patch

from application.application_manager import (
    prepare_application,
    classify_application_route,
)


def make_preparation_result(portal):
    return {
        "portal": portal,
        "inspection": {
            "fields": [
                {
                    "name": "email",
                    "label": "Email",
                    "type": "email",
                }
            ],
            "submission_performed": False,
        },
        "field_mapping": {
            "fields": [
                {
                    "field": "email",
                    "value": "candidate@example.com",
                    "status": "mapped",
                    "reason": None,
                }
            ],
            "mapped_count": 1,
            "missing_count": 0,
            "manual_review_count": 0,
            "ready_for_review": True,
            "submission_performed": False,
        },
        "ready_for_review": True,
        "submission_performed": False,
    }


def make_browser_context():
    browser = MagicMock()
    page = MagicMock()
    browser.__enter__.return_value = page
    browser.__exit__.return_value = False
    return browser, page


def test_unsupported_portal_uses_manual_fallback():
    result = prepare_application({
        "title": "Python Developer",
        "company": "Example",
        "job_url": "https://example.com/careers/123",
    })

    assert result["status"] == "manual_required"
    assert result["submission_performed"] is False


def test_missing_url_uses_manual_fallback():
    result = prepare_application({
        "title": "AI Engineer",
        "company": "Example",
    })

    assert result["status"] == "manual_required"


@patch("application.application_manager.browser_session")
@patch("application.application_manager.GreenhouseAdapter.prepare")
def test_greenhouse_adapter_is_selected(
    mock_prepare,
    mock_browser_session,
):
    browser, page = make_browser_context()
    mock_browser_session.return_value = browser
    mock_prepare.return_value = make_preparation_result("greenhouse")

    profile = {
        "personal_info": {
            "email": "candidate@example.com"
        }
    }

    result = prepare_application(
        {
            "title": "Python Developer",
            "company": "Example",
            "job_url": "https://boards.greenhouse.io/example/jobs/123",
        },
        candidate_profile=profile,
    )

    assert result["status"] == "prepared"
    assert result["portal"] == "greenhouse"
    assert result["ready_for_review"] is True
    assert result["submission_performed"] is False

    mock_prepare.assert_called_once_with(
        page,
        profile,
        {
            "title": "Python Developer",
            "company": "Example",
            "job_url": "https://boards.greenhouse.io/example/jobs/123",
        },
    )


@patch("application.application_manager.browser_session")
@patch("application.application_manager.LeverAdapter.prepare")
def test_lever_adapter_is_selected(
    mock_prepare,
    mock_browser_session,
):
    browser, page = make_browser_context()
    mock_browser_session.return_value = browser
    mock_prepare.return_value = make_preparation_result("lever")

    profile = {
        "personal_info": {
            "email": "candidate@example.com"
        }
    }

    result = prepare_application(
        {
            "title": "AI Engineer",
            "company": "Example",
            "job_url": "https://jobs.lever.co/example/123",
        },
        candidate_profile=profile,
    )

    assert result["status"] == "prepared"
    assert result["portal"] == "lever"
    assert result["submission_performed"] is False

    mock_prepare.assert_called_once_with(
        page,
        profile,
        {
            "title": "AI Engineer",
            "company": "Example",
            "job_url": "https://jobs.lever.co/example/123",
        },
    )


@patch("application.application_manager.browser_session")
@patch("application.application_manager.GreenhouseAdapter.prepare")
def test_candidate_profile_is_passed_to_adapter(
    mock_prepare,
    mock_browser_session,
):
    browser, _ = make_browser_context()
    mock_browser_session.return_value = browser
    mock_prepare.return_value = make_preparation_result("greenhouse")

    profile = {
        "personal_info": {
            "email": "candidate@example.com"
        }
    }

    prepare_application(
        {
            "job_url": "https://boards.greenhouse.io/example/jobs/123"
        },
        candidate_profile=profile,
    )

    assert mock_prepare.call_args.args[1] == profile


@patch("application.application_manager.browser_session")
@patch("application.application_manager.GreenhouseAdapter.prepare")
def test_missing_profile_information_is_not_marked_ready(
    mock_prepare,
    mock_browser_session,
):
    browser, _ = make_browser_context()
    mock_browser_session.return_value = browser

    preparation = make_preparation_result("greenhouse")
    preparation["ready_for_review"] = False
    preparation["field_mapping"]["mapped_count"] = 0
    preparation["field_mapping"]["missing_count"] = 1
    preparation["field_mapping"]["ready_for_review"] = False

    mock_prepare.return_value = preparation

    result = prepare_application(
        {
            "job_url": "https://boards.greenhouse.io/example/jobs/123"
        },
        candidate_profile={"personal_info": {}},
    )

    assert result["status"] == "prepared"
    assert result["ready_for_review"] is False
    assert result["field_mapping"]["missing_count"] == 1
    assert result["submission_performed"] is False


@patch("application.application_manager.browser_session")
def test_browser_failure_uses_manual_fallback(mock_browser_session):
    mock_browser_session.side_effect = RuntimeError("Browser unavailable")

    result = prepare_application({
        "title": "AI Engineer",
        "company": "Example",
        "job_url": "https://jobs.lever.co/example/123",
    })

    assert result["status"] == "manual_required"
    assert "Application preparation failed" in result["reason"]


def test_classify_greenhouse_route_without_opening_url():
    result = classify_application_route({
        "job_url": "https://boards.greenhouse.io/example/jobs/123"
    })

    assert result["application_route"] == "supported_portal"
    assert result["portal"] == "greenhouse"


def test_classify_lever_route_without_opening_url():
    result = classify_application_route({
        "job_url": "https://jobs.lever.co/example/123"
    })

    assert result["application_route"] == "supported_portal"
    assert result["portal"] == "lever"


def test_unsupported_portal_is_manual_required():
    result = classify_application_route({
        "job_url": "https://example.com/careers/123"
    })

    assert result["application_route"] == "manual_required"
    assert result["portal"] is None


def test_missing_url_is_manual_required():
    result = classify_application_route({})

    assert result["application_route"] == "manual_required"
    assert "missing" in result["reason"].lower()
