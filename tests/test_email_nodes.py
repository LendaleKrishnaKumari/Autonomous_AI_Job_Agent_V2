
from unittest.mock import patch, MagicMock

from agent.nodes.email_nodes import (
    create_application_email,
    draft_application_emails_node,
)


def test_create_application_email():
    draft = create_application_email({
        "title": "Python Developer",
        "company": "ABC Technologies",
    })

    assert draft["subject"] == "Application for Python Developer"
    assert "ABC Technologies" in draft["body"]
    assert draft["status"] == "draft"


def test_email_node_creates_draft():
    job = {
        "job_hash": "email001",
        "title": "Python Developer",
        "company": "ABC Technologies",
    }

    application = {
        "job_id": 101,
        "job_hash": "email001",
        "job": job,
        "status": "dry_run",
    }

    with patch("agent.nodes.email_nodes.db_manager") as db:
        db.fetch_one.return_value = None

        result = draft_application_emails_node({
            "filtered_jobs": [job],
            "application_results": [application],
        })

    assert len(result["email_drafts"]) == 1
    assert result["email_drafts"][0]["job_id"] == 101
    db.create_email_draft.assert_called_once()


def test_email_node_skips_existing_draft():
    application = {
        "job_id": 102,
        "status": "dry_run",
        "job": {"title": "AI Engineer"},
    }

    with patch("agent.nodes.email_nodes.db_manager") as db:
        db.fetch_one.return_value = {"id": 5}

        result = draft_application_emails_node({
            "application_results": [application],
        })

    assert result["email_drafts"] == []
    db.create_email_draft.assert_not_called()


def test_email_node_does_not_send_emails():
    with patch("agent.nodes.email_nodes.db_manager"):
        result = draft_application_emails_node({
            "application_results": [],
        })

    assert result["emails_sent"] == 0
    assert any(
        "drafts only" in warning
        for warning in result["warnings"]
    )


def test_email_node_handles_database_error():
    with patch("agent.nodes.email_nodes.db_manager") as db:
        db.init_db.side_effect = Exception("Database unavailable")

        result = draft_application_emails_node({
            "application_results": [],
        })

    assert result["email_drafts"] == []
    assert any(
        "Email drafting failed" in error
        for error in result["errors"]
    )

def test_email_node_links_verified_company_contact():
    job = {
        "job_hash": "verified001",
        "title": "Python Developer",
        "company": "ABC Technologies",
    }
    application = {
        "job_id": 201,
        "job_hash": "verified001",
        "job": job,
        "status": "dry_run",
    }

    with patch("agent.nodes.email_nodes.db_manager") as db:
        db.fetch_one.side_effect = [
            None,
            {
                "id": 7,
                "name": "HR Team",
                "email": "hr@abc.com",
                "company": "ABC Technologies",
            },
        ]

        result = draft_application_emails_node({
            "filtered_jobs": [job],
            "application_results": [application],
        })

    assert result["email_drafts"][0]["contact_id"] == 7
    assert result["email_drafts"][0]["recipient_email"] == "hr@abc.com"

    db.create_email_draft.assert_called_once()

    insert_call = db.create_email_draft.call_args
    assert insert_call.kwargs["contact_id"] == 7
    assert insert_call.kwargs["recipient_email"] == "hr@abc.com"
    assert insert_call.kwargs["job_id"] == 201


def test_email_node_leaves_draft_unlinked_without_verified_contact():
    job = {
        "job_hash": "unverified001",
        "title": "AI Engineer",
        "company": "Unknown Technologies",
    }
    application = {
        "job_id": 202,
        "job_hash": "unverified001",
        "job": job,
        "status": "dry_run",
    }

    with patch("agent.nodes.email_nodes.db_manager") as db:
        db.fetch_one.side_effect = [None, None]

        result = draft_application_emails_node({
            "filtered_jobs": [job],
            "application_results": [application],
        })

    assert len(result["email_drafts"]) == 1
    assert result["email_drafts"][0]["contact_id"] is None
    assert result["email_drafts"][0]["recipient_email"] is None
    assert any("No verified HR contact" in w for w in result["warnings"])


def test_email_node_queries_only_verified_contacts():
    job = {
        "job_hash": "verified002",
        "title": "ML Engineer",
        "company": "ABC Technologies",
    }
    application = {
        "job_id": 203,
        "job_hash": "verified002",
        "job": job,
        "status": "dry_run",
    }

    with patch("agent.nodes.email_nodes.db_manager") as db:
        db.fetch_one.side_effect = [None, None]

        draft_application_emails_node({
            "filtered_jobs": [job],
            "application_results": [application],
        })

    contact_query = db.fetch_one.call_args_list[1].args[0]
    assert "verified = 1" in contact_query
    assert "lower(trim(company))" in contact_query


def test_email_node_never_sends_when_contact_is_linked():
    job = {
        "job_hash": "verified003",
        "title": "Software Engineer",
        "company": "ABC Technologies",
    }
    application = {
        "job_id": 204,
        "job_hash": "verified003",
        "job": job,
        "status": "dry_run",
    }

    with patch("agent.nodes.email_nodes.db_manager") as db:
        db.fetch_one.side_effect = [
            None,
            {
                "id": 8,
                "email": "hr@abc.com",
                "company": "ABC Technologies",
            },
        ]

        result = draft_application_emails_node({
            "filtered_jobs": [job],
            "application_results": [application],
        })

    assert result["emails_sent"] == 0


def test_email_node_skips_supported_portal_applications():
    job = {
        "job_hash": "greenhouse_email001",
        "title": "Python Developer",
        "company": "ABC Technologies",
    }

    application = {
        "job_id": 301,
        "job_hash": "greenhouse_email001",
        "job": job,
        "status": "dry_run",
        "application_route": "supported_portal",
        "portal": "greenhouse",
    }

    with patch("agent.nodes.email_nodes.db_manager") as db:
        result = draft_application_emails_node({
            "filtered_jobs": [job],
            "application_results": [application],
        })

    assert result["email_drafts"] == []
    db.execute_query.assert_not_called()