
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from agent import runner


@pytest.fixture
def mock_runner_dependencies(monkeypatch, tmp_path):
    """Mock external dependencies used by the agent runner."""

    monkeypatch.setattr(runner, "setup_logging", MagicMock())
    monkeypatch.setattr(
        runner.settings,
        "validate_settings",
        MagicMock(),
    )
    monkeypatch.setattr(runner.db_manager, "init_db", MagicMock())
    monkeypatch.setattr(
        runner.db_manager,
        "start_run",
        MagicMock(return_value=101),
    )
    monkeypatch.setattr(
        runner.db_manager,
        "finish_run",
        MagicMock(),
    )

    report_path = tmp_path / "daily_report_test.html"

    graph = MagicMock()
    graph.invoke.return_value = {
        "run_id": 101,
        "run_status": "running",
        "started_at": "2026-11-26T09:00:00+05:30",
        "jobs_scraped": 100,
        "jobs_filtered": 10,
        "jobs_scored": 100,
        "applications_attempted": 2,
        "email_drafts": [],
        "emails_sent": 0,
        "hr_drip_results": [],
        "hr_drips_sent": 0,
        "errors": [],
        "warnings": [],
        "report_path": str(report_path),
        "run_summary": {},
    }

    monkeypatch.setattr(runner, "agent_graph", graph)

    monkeypatch.setattr(
        runner,
        "generate_daily_report",
        lambda state: (
            f"<html><body>Run status: {state['run_status']}</body></html>"
        ),
    )

    return graph, report_path


def test_run_agent_success(mock_runner_dependencies):
    """Successful execution should mark the run completed."""

    graph, report_path = mock_runner_dependencies

    result = runner.run_agent(dry_run=True)

    assert result["run_id"] == 101
    assert result["run_status"] == "completed"
    assert result["dry_run"] is True

    assert graph.invoke.call_count == 1
    assert report_path.exists()
    assert "Run status: completed" in report_path.read_text(
        encoding="utf-8"
    )

    runner.db_manager.finish_run.assert_called_once()

    finish_args = runner.db_manager.finish_run.call_args.kwargs

    assert finish_args["run_id"] == 101
    assert finish_args["status"] == "completed"


def test_run_agent_with_errors_marks_completed_with_errors(
    mock_runner_dependencies,
):
    """Recorded workflow errors should update the final run status."""

    graph, report_path = mock_runner_dependencies

    graph.invoke.return_value["errors"] = ["Test workflow error"]

    result = runner.run_agent(dry_run=True)

    assert result["run_status"] == "completed_with_errors"
    assert "Test workflow error" in result["errors"]

    finish_args = runner.db_manager.finish_run.call_args.kwargs

    assert finish_args["status"] == "completed_with_errors"
    assert finish_args["error_message"] == "Test workflow error"

    assert report_path.exists()
    assert "Run status: completed_with_errors" in (
        report_path.read_text(encoding="utf-8")
    )


def test_run_agent_failure_marks_run_failed(
    mock_runner_dependencies,
):
    """Unexpected exceptions should mark the run as failed."""

    graph, _ = mock_runner_dependencies

    graph.invoke.side_effect = RuntimeError("Simulated graph failure")

    with pytest.raises(RuntimeError, match="Simulated graph failure"):
        runner.run_agent(dry_run=True)

    finish_args = runner.db_manager.finish_run.call_args.kwargs

    assert finish_args["run_id"] == 101
    assert finish_args["status"] == "failed"
    assert finish_args["error_message"] == "Simulated graph failure"


def test_run_agent_uses_configured_dry_run(
    mock_runner_dependencies,
    monkeypatch,
):
    """When dry_run is omitted, the configured setting is used."""

    graph, _ = mock_runner_dependencies

    monkeypatch.setattr(runner.settings, "DRY_RUN", True)

    result = runner.run_agent()

    assert result["dry_run"] is True

    initial_state = graph.invoke.call_args.args[0]
    assert initial_state["dry_run"] is True


def test_run_agent_respects_explicit_dry_run_value(
    mock_runner_dependencies,
):
    """An explicitly supplied dry_run value overrides the setting."""

    graph, _ = mock_runner_dependencies

    result = runner.run_agent(dry_run=False)

    assert result["dry_run"] is False

    initial_state = graph.invoke.call_args.args[0]
    assert initial_state["dry_run"] is False


from types import SimpleNamespace


def test_run_agent_for_user_success(mock_runner_dependencies, monkeypatch):
    graph, report_path = mock_runner_dependencies

    monkeypatch.setattr(
        runner.auth_manager,
        "get_user_by_id",
        lambda user_id: SimpleNamespace(
            id=str(user_id),
            is_active=True,
            is_admin=False,
        ),
    )

    result = runner.run_agent_for_user(7)

    assert result["run_id"] == 101
    assert result["user_id"] == 7
    assert result["dry_run"] is True
    assert result["emails_sent"] == 0
    assert result["run_status"] == "completed"

    initial_state = graph.invoke.call_args.args[0]
    assert initial_state["user_id"] == 7
    assert initial_state["dry_run"] is True

    runner.db_manager.start_run.assert_called_once_with(user_id=7)
    runner.db_manager.finish_run.assert_called_once()

    finish_args = runner.db_manager.finish_run.call_args.kwargs
    assert finish_args["user_id"] == 7
    assert finish_args["status"] == "completed"

    assert report_path.exists()


def test_run_agent_for_user_rejects_missing_user(
    mock_runner_dependencies,
    monkeypatch,
):
    monkeypatch.setattr(
        runner.auth_manager,
        "get_user_by_id",
        lambda user_id: None,
    )

    with pytest.raises(PermissionError, match="missing or inactive"):
        runner.run_agent_for_user(7)

    runner.db_manager.start_run.assert_not_called()


def test_run_agent_for_user_rejects_inactive_user(
    mock_runner_dependencies,
    monkeypatch,
):
    monkeypatch.setattr(
        runner.auth_manager,
        "get_user_by_id",
        lambda user_id: SimpleNamespace(is_active=False),
    )

    with pytest.raises(PermissionError, match="missing or inactive"):
        runner.run_agent_for_user(7)

    runner.db_manager.start_run.assert_not_called()


def test_run_agent_for_user_rejects_invalid_user_id(
    mock_runner_dependencies,
):
    with pytest.raises(ValueError):
        runner.run_agent_for_user("invalid")

    runner.db_manager.start_run.assert_not_called()
