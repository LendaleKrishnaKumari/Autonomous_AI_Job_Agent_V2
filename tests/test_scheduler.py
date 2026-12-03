
from unittest.mock import MagicMock

import pytest

from agent import scheduler as scheduler_module


@pytest.fixture
def mock_scheduler(monkeypatch):
    """Replace BlockingScheduler with a mock scheduler."""

    scheduler_instance = MagicMock()

    scheduler_class = MagicMock(
        return_value=scheduler_instance
    )

    monkeypatch.setattr(
        scheduler_module,
        "BlockingScheduler",
        scheduler_class,
    )

    monkeypatch.setattr(
        scheduler_module.settings,
        "TIMEZONE",
        "Asia/Kolkata",
    )

    monkeypatch.setattr(
        scheduler_module.settings,
        "SCHEDULE_TIME",
        "09:30",
    )

    return scheduler_class, scheduler_instance




def test_scheduler_registers_daily_job(mock_scheduler):
    """Scheduler should register the daily agent job."""

    scheduler_class, scheduler_instance = mock_scheduler

    scheduler_module.start_scheduler(dry_run=True)

    scheduler_class.assert_called_once()
    scheduler_instance.add_job.assert_called_once()
    scheduler_instance.start.assert_called_once()

    args, kwargs = scheduler_instance.add_job.call_args

    trigger = kwargs["trigger"]

    assert isinstance(trigger, scheduler_module.CronTrigger)

    # Verify configured schedule using field names.
    trigger_fields = {
        field.name: str(field)
        for field in trigger.fields
    }

    assert trigger_fields["hour"] == "9"
    assert trigger_fields["minute"] == "30"

    assert kwargs["id"] == "daily_job_agent"
    assert kwargs["name"] == "Daily Autonomous Job Agent"
    assert kwargs["replace_existing"] is True
    assert kwargs["max_instances"] == 1
    assert kwargs["coalesce"] is True
    assert kwargs["misfire_grace_time"] == 3600




def test_scheduler_uses_configured_timezone(mock_scheduler):
    """Scheduler should use the configured timezone."""

    scheduler_class, _ = mock_scheduler

    scheduler_module.start_scheduler(dry_run=True)

    scheduler_kwargs = scheduler_class.call_args.kwargs

    assert str(scheduler_kwargs["timezone"]) == "Asia/Kolkata"


def test_scheduler_handles_keyboard_interrupt(mock_scheduler):
    """Scheduler should shut down safely after interruption."""

    _, scheduler_instance = mock_scheduler

    scheduler_instance.start.side_effect = KeyboardInterrupt

    scheduler_module.start_scheduler(dry_run=True)

    scheduler_instance.shutdown.assert_called_once_with(
        wait=False
    )


def test_scheduler_rejects_invalid_schedule_time(
    mock_scheduler,
    monkeypatch,
):
    """Invalid schedule times should be rejected."""

    scheduler_class, _ = mock_scheduler

    monkeypatch.setattr(
        scheduler_module.settings,
        "SCHEDULE_TIME",
        "25:75",
    )

    with pytest.raises(ValueError):
        scheduler_module.start_scheduler(dry_run=True)

    scheduler_class.assert_not_called()


def test_scheduler_uses_configured_dry_run(
    mock_scheduler,
    monkeypatch,
):
    """Omitted dry_run should use the application setting."""

    _, scheduler_instance = mock_scheduler

    monkeypatch.setattr(
        scheduler_module.settings,
        "DRY_RUN",
        True,
    )

    scheduler_module.start_scheduler()

    scheduler_instance.add_job.assert_called_once()

    job_function = scheduler_instance.add_job.call_args.args[0]

    assert callable(job_function)
