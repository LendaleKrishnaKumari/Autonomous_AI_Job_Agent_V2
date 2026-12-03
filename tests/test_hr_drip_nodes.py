from unittest.mock import Mock
from agent.nodes.hr_drip_nodes import (
    create_hr_drip_email,
    hr_drip_node,
)


def test_create_hr_drip_email():
    draft = create_hr_drip_email(
        {"name": "HR Team", "company": "Example"},
        {"title": "Python Developer"},
    )

    assert draft["status"] == "draft"
    assert "Python Developer" in draft["subject"]
    assert "[Your Name]" in draft["body"]


def test_hr_drip_skips_when_no_verified_contacts(monkeypatch):
    from agent.nodes import hr_drip_nodes

    monkeypatch.setattr(
        hr_drip_nodes.db_manager,
        "init_db",
        lambda: None,
    )
    monkeypatch.setattr(
        hr_drip_nodes.db_manager,
        "fetch_all",
        lambda *args: [],
    )

    result = hr_drip_node({"errors": [], "warnings": []})

    assert result["hr_drip_results"] == []
    assert result["hr_drips_sent"] == 0
    assert any("No verified HR contacts" in w for w in result["warnings"])


def test_hr_drip_does_not_send_emails(monkeypatch):
    from agent.nodes import hr_drip_nodes

    monkeypatch.setattr(
        hr_drip_nodes.db_manager,
        "init_db",
        lambda: None,
    )
    monkeypatch.setattr(
        hr_drip_nodes.db_manager,
        "fetch_all",
        lambda *args: [],
    )

    result = hr_drip_node({"errors": [], "warnings": []})

    assert result["hr_drips_sent"] == 0


def test_hr_drip_skips_dry_run_applications(monkeypatch):
    from agent.nodes import hr_drip_nodes

    monkeypatch.setattr(
        hr_drip_nodes.db_manager,
        "init_db",
        lambda: None,
    )
    monkeypatch.setattr(
        hr_drip_nodes.db_manager,
        "fetch_all",
        lambda *args: [
            {
                "id": 1,
                "name": "HR Team",
                "email": "hr@example.com",
                "company": "Example",
                "verified": 1,
            }
        ],
    )

    create_drip_outreach_mock = Mock()
    monkeypatch.setattr(
        hr_drip_nodes.db_manager,
        "create_drip_outreach",
        create_drip_outreach_mock,
    )

    result = hr_drip_nodes.hr_drip_node({
        "application_results": [{
            "job_id": 101,
            "status": "dry_run",
            "job": {
                "title": "Python Developer",
                "company": "Example",
            },
        }],
        "errors": [],
        "warnings": [],
    })

    assert result["hr_drip_results"] == []
    create_drip_outreach_mock.assert_not_called()


def test_hr_drip_creates_draft_for_applied_application(monkeypatch):
    from unittest.mock import MagicMock
    from agent.nodes import hr_drip_nodes

    db = hr_drip_nodes.db_manager

    monkeypatch.setattr(db, "init_db", lambda: None)
    monkeypatch.setattr(
        db,
        "fetch_all",
        lambda *args: [{
            "id": 1,
            "name": "HR Team",
            "email": "hr@example.com",
            "company": "Example",
            "verified": 1,
        }],
    )
    monkeypatch.setattr(db, "fetch_one", lambda *args: None)
    create_drip_outreach_mock = MagicMock(return_value=501)
    monkeypatch.setattr(
        db,
        "create_drip_outreach",
        create_drip_outreach_mock,
    )

    result = hr_drip_nodes.hr_drip_node({
        "application_results": [{
            "job_id": 102,
            "status": "applied",
            "job": {
                "title": "Python Developer",
                "company": "Example",
            },
        }],
        "errors": [],
        "warnings": [],
    })

    assert len(result["hr_drip_results"]) == 1
    assert result["hr_drip_results"][0]["job_id"] == 102
    assert result["hr_drips_sent"] == 0
    create_drip_outreach_mock.assert_called_once()

    call_kwargs = create_drip_outreach_mock.call_args.kwargs
    assert call_kwargs["hr_contact_id"] == 1
    assert call_kwargs["job_id"] == 102
    assert call_kwargs["follow_up_number"] == 1