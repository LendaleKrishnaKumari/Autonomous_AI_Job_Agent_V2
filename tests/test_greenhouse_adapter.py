from unittest.mock import MagicMock

from application.greenhouse_adapter import GreenhouseAdapter


def test_greenhouse_adapter_portal_name():
    adapter = GreenhouseAdapter()
    assert adapter.portal_name == "greenhouse"


def test_inspect_rejects_missing_job_url():
    adapter = GreenhouseAdapter()
    page = MagicMock()

    try:
        adapter.inspect(page, {})
        assert False, "Expected ValueError"
    except ValueError as error:
        assert "Job URL is missing" in str(error)

    page.goto.assert_not_called()


def test_inspect_discovers_visible_fields():
    adapter = GreenhouseAdapter()
    page = MagicMock()

    fields = [
        {
            "name": "email",
            "id": "email",
            "label": "Email",
            "type": "email",
        },
        {
            "name": "phone",
            "id": "phone",
            "label": "Phone",
            "type": "text",
        },
    ]

    page.locator.return_value.count.return_value = 2
    page.locator.return_value.nth.side_effect = [
        create_mock_element(fields[0], True),
        create_mock_element(fields[1], False),
    ]

    result = adapter.inspect(
        page,
        {"job_url": "https://boards.greenhouse.io/example"},
    )

    assert result["portal"] == "greenhouse"
    assert len(result["fields"]) == 1
    assert result["fields"][0]["label"] == "Email"
    assert result["submission_performed"] is False


def create_mock_element(data, visible):
    element = MagicMock()
    element.is_visible.return_value = visible
    element.get_attribute.side_effect = lambda name: data.get(name)

    label = MagicMock()
    label.count.return_value = 1
    label.first.inner_text.return_value = data["label"]

    element.page.locator.return_value = label

    return element


def test_prepare_maps_candidate_profile():
    adapter = GreenhouseAdapter()

    adapter.inspect = MagicMock(return_value={
        "portal": "greenhouse",
        "fields": [
            {
                "name": "email",
                "id": "email",
                "label": "Email",
                "type": "email",
            }
        ],
        "submission_performed": False,
    })

    page = MagicMock()
    profile = {
        "personal_info": {
            "email": "candidate@example.com"
        }
    }

    result = adapter.prepare(
        page,
        profile,
        {"job_url": "https://boards.greenhouse.io/example"},
    )

    assert result["portal"] == "greenhouse"
    assert result["field_mapping"]["mapped_count"] == 1
    assert result["ready_for_review"] is True
    assert result["submission_performed"] is False