
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from agent.runner import run_agent
from config import settings

logger = logging.getLogger(__name__)


def start_scheduler(dry_run=None):
    """Run the agent every day at the configured local time."""

    if dry_run is None:
        dry_run = settings.DRY_RUN

    try:
        hour_text, minute_text = settings.SCHEDULE_TIME.split(":")
        hour = int(hour_text)
        minute = int(minute_text)

        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError

    except ValueError:
        raise ValueError(
            "SCHEDULE_TIME must use valid HH:MM format."
        )

    timezone = ZoneInfo(settings.TIMEZONE)

    scheduler = BlockingScheduler(timezone=timezone)

    trigger = CronTrigger(
        hour=hour,
        minute=minute,
        timezone=timezone,
    )

    scheduler.add_job(
        lambda: run_agent(dry_run=dry_run),
        trigger=trigger,
        id="daily_job_agent",
        name="Daily Autonomous Job Agent",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )

    logger.info(
        "Scheduler started. Next configured execution: %s (%s)",
        settings.SCHEDULE_TIME,
        settings.TIMEZONE,
    )

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler shutdown requested.")
        scheduler.shutdown(wait=False)
