
from unittest.mock import patch, MagicMock

from agent.nodes.application_nodes import apply_jobs_node


def test_application_node_dry_run():
    job = {
        "job_hash": "hash001",
        "title": "Python Developer",
    }

    with patch("agent.nodes.application_nodes.db_manager") as db:
        db.insert_job.return_value = 101
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 201

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 1
    assert result["applications"][0]["status"] == "dry_run"
    db.create_application.assert_called_once()


def test_application_node_skips_duplicate():
    job = {"job_hash": "hash002", "title": "AI Engineer"}

    existing_job = {"id": 102}
    existing_application = {"id": 202, "status": "dry_run"}

    with patch("agent.nodes.application_nodes.db_manager") as db:
        db.insert_job.return_value = None
        db.get_job_by_hash.return_value = existing_job
        db.get_application_by_job_id.return_value = existing_application

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 0
    assert result["applications"][0]["status"] == "duplicate_skipped"
    db.create_application.assert_not_called()


def test_application_node_blocks_live_submission():
    with patch("agent.nodes.application_nodes.db_manager") as db:
        result = apply_jobs_node({
            "filtered_jobs": [
                {"job_hash": "hash003", "title": "Developer"}
            ],
            "dry_run": False,
        })

    assert result["applications_attempted"] == 0
    assert result["applications"] == []
    assert any(
        "not implemented" in warning
        for warning in result["warnings"]
    )
    db.create_application.assert_not_called()


def test_application_node_handles_missing_hash():
    with patch("agent.nodes.application_nodes.db_manager"):
        result = apply_jobs_node({
            "filtered_jobs": [{"title": "Developer"}],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 0
    assert any(
        "without job_hash" in error
        for error in result["errors"]
    )



def test_application_node_never_processes_manual_review_jobs():
    manual_review_job = {
        "job_hash": "manual001",
        "title": "Python Developer",
        "eligibility_status": "Uncertain",
        "requires_manual_review": True,
    }

    with patch("agent.nodes.application_nodes.db_manager") as db:
        result = apply_jobs_node({
            "filtered_jobs": [],
            "manual_review_jobs": [manual_review_job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 0
    assert result["applications"] == []
    db.insert_job.assert_not_called()
    db.create_application.assert_not_called()



def test_application_node_rejects_uncertain_jobs():
    job = {
        "job_hash": "uncertain001",
        "title": "Python Developer",
        "eligibility_status": "Uncertain",
    }

    with patch("agent.nodes.application_nodes.db_manager") as db:
        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 0
    assert result["applications"] == []
    assert any(
        "eligibility review" in warning
        for warning in result["warnings"]
    )
    db.insert_job.assert_not_called()
    db.create_application.assert_not_called()


def test_application_node_rejects_ineligible_jobs():
    job = {
        "job_hash": "ineligible001",
        "title": "Senior Developer",
        "eligibility_status": "Ineligible",
    }

    with patch("agent.nodes.application_nodes.db_manager") as db:
        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 0
    assert result["applications"] == []
    db.insert_job.assert_not_called()
    db.create_application.assert_not_called()


def test_application_node_rejects_manual_review_flag_even_if_eligible():
    job = {
        "job_hash": "manual002",
        "title": "AI Engineer",
        "eligibility_status": "Eligible",
        "requires_manual_review": True,
    }

    with patch("agent.nodes.application_nodes.db_manager") as db:
        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 0
    assert result["applications"] == []
    db.insert_job.assert_not_called()
    db.create_application.assert_not_called()



def test_application_node_records_supported_portal_route():
    job = {
        "job_hash": "greenhouse001",
        "title": "Python Developer",
        "job_url": "https://boards.greenhouse.io/example/jobs/123",
        "eligibility_status": "Eligible",
    }

    with patch("agent.nodes.application_nodes.db_manager") as db:
        db.insert_job.return_value = 301
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 401

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    application = result["applications"][0]

    assert application["status"] == "dry_run"
    assert application["application_route"] == "supported_portal"
    assert application["portal"] == "greenhouse"
    assert application["submission_performed"] is False


def test_application_node_records_manual_required_route():
    job = {
        "job_hash": "unsupported001",
        "title": "Python Developer",
        "job_url": "https://example.com/careers/123",
        "eligibility_status": "Eligible",
    }

    with patch("agent.nodes.application_nodes.db_manager") as db:
        db.insert_job.return_value = 302
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 402

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    application = result["applications"][0]

    assert application["status"] == "dry_run"
    assert application["application_route"] == "manual_required"
    assert application["portal"] is None
    assert application["submission_performed"] is False


def test_application_preparation_disabled_by_default():
    job = {
        "job_hash": "prep_disabled001",
        "title": "Python Developer",
        "job_url": "https://boards.greenhouse.io/example/jobs/123",
        "eligibility_status": "Eligible",
    }

    with (
        patch("agent.nodes.application_nodes.db_manager") as db,
        patch("agent.nodes.application_nodes.settings.ENABLE_APPLICATION_PREPARATION", False),
        patch("agent.nodes.application_nodes.prepare_application") as prepare,
    ):
        db.insert_job.return_value = 501
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 601

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    prepare.assert_not_called()

    application = result["applications"][0]
    assert application["preparation_attempted"] is False
    assert application["preparation_result"] is None


def test_application_preparation_enabled_for_greenhouse():
    job = {
        "job_hash": "prep_greenhouse001",
        "title": "Python Developer",
        "job_url": "https://boards.greenhouse.io/example/jobs/123",
        "eligibility_status": "Eligible",
    }

    preparation_result = {
        "status": "prepared",
        "portal": "greenhouse",
        "ready_for_review": True,
        "submission_performed": False,
    }

    with (
        patch("agent.nodes.application_nodes.db_manager") as db,
        patch("agent.nodes.application_nodes.settings.ENABLE_APPLICATION_PREPARATION", True),
        patch(
            "agent.nodes.application_nodes.prepare_application",
            return_value=preparation_result,
        ) as prepare,
    ):
        db.insert_job.return_value = 502
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 602

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    prepare.assert_called_once_with(job)

    application = result["applications"][0]
    assert application["preparation_attempted"] is True
    assert application["preparation_result"] == preparation_result
    assert application["submission_performed"] is False


def test_application_preparation_enabled_for_lever():
    job = {
        "job_hash": "prep_lever001",
        "title": "AI Engineer",
        "job_url": "https://jobs.lever.co/example/123",
        "eligibility_status": "Eligible",
    }

    preparation_result = {
        "status": "prepared",
        "portal": "lever",
        "ready_for_review": False,
        "submission_performed": False,
    }

    with (
        patch("agent.nodes.application_nodes.db_manager") as db,
        patch("agent.nodes.application_nodes.settings.ENABLE_APPLICATION_PREPARATION", True),
        patch(
            "agent.nodes.application_nodes.prepare_application",
            return_value=preparation_result,
        ) as prepare,
    ):
        db.insert_job.return_value = 503
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 603

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    prepare.assert_called_once_with(job)

    application = result["applications"][0]
    assert application["preparation_attempted"] is True
    assert application["preparation_result"]["portal"] == "lever"
    assert application["preparation_result"]["ready_for_review"] is False
    assert application["submission_performed"] is False


def test_application_preparation_not_called_for_unsupported_portal():
    job = {
        "job_hash": "prep_unsupported001",
        "title": "Python Developer",
        "job_url": "https://example.com/careers/123",
        "eligibility_status": "Eligible",
    }

    with (
        patch("agent.nodes.application_nodes.db_manager") as db,
        patch("agent.nodes.application_nodes.settings.ENABLE_APPLICATION_PREPARATION", True),
        patch("agent.nodes.application_nodes.prepare_application") as prepare,
    ):
        db.insert_job.return_value = 504
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 604

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    prepare.assert_not_called()

    application = result["applications"][0]
    assert application["preparation_attempted"] is False
    assert application["preparation_result"] is None
    assert application["application_route"] == "manual_required"


def test_application_preparation_failure_does_not_block_tracking():
    job = {
        "job_hash": "prep_failure001",
        "title": "Python Developer",
        "job_url": "https://boards.greenhouse.io/example/jobs/123",
        "eligibility_status": "Eligible",
    }

    with (
        patch("agent.nodes.application_nodes.db_manager") as db,
        patch(
            "agent.nodes.application_nodes.settings.ENABLE_APPLICATION_PREPARATION",
            True,
        ),
        patch(
            "agent.nodes.application_nodes.prepare_application",
            side_effect=RuntimeError("Browser unavailable"),
        ),
    ):
        db.insert_job.return_value = 701
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 801

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 1
    assert result["applications"][0]["status"] == "dry_run"
    assert result["applications"][0]["preparation_result"]["status"] == "preparation_failed"
    assert result["applications"][0]["submission_performed"] is False
    assert any("Dry-run application tracking will continue" in warning for warning in result["warnings"])
    db.create_application.assert_called_once()



def test_application_preparation_incomplete_mapping_generates_warning():
    job = {
        "job_hash": "prep_incomplete001",
        "title": "AI Engineer",
        "job_url": "https://jobs.lever.co/example/123",
        "eligibility_status": "Eligible",
    }

    preparation_result = {
        "status": "prepared",
        "portal": "lever",
        "ready_for_review": False,
        "submission_performed": False,
    }

    with (
        patch("agent.nodes.application_nodes.db_manager") as db,
        patch(
            "agent.nodes.application_nodes.settings.ENABLE_APPLICATION_PREPARATION",
            True,
        ),
        patch(
            "agent.nodes.application_nodes.prepare_application",
            return_value=preparation_result,
        ),
    ):
        db.insert_job.return_value = 702
        db.get_application_by_job_id.return_value = None
        db.create_application.return_value = 802

        result = apply_jobs_node({
            "filtered_jobs": [job],
            "dry_run": True,
        })

    assert result["applications_attempted"] == 1
    assert result["applications"][0]["preparation_result"]["ready_for_review"] is False
    assert any("needs additional review" in warning for warning in result["warnings"])
    assert result["applications"][0]["submission_performed"] is False
