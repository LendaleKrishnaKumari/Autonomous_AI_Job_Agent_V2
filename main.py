
import argparse
import logging

from agent.runner import run_agent
from agent.scheduler import start_scheduler
from config import settings
from config.logging_config import setup_logging


def main():
    parser = argparse.ArgumentParser(
        description="Autonomous AI Job Application Agent"
    )

    parser.add_argument(
        "--run-now",
        action="store_true",
        help="Execute the agent immediately and exit.",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Force safe dry-run execution.",
    )

    args = parser.parse_args()

    setup_logging()
    logging.info("Starting Autonomous AI Job Application Agent")

    dry_run = args.dry_run or settings.DRY_RUN

    if args.run_now:
        result = run_agent(dry_run=dry_run)

        print("\n========== AGENT RUN SUMMARY ==========")
        print(f"Run ID: {result.get('run_id')}")
        print(f"Status: {result.get('run_status')}")
        print(f"Dry run: {dry_run}")
        print(f"Jobs scraped: {result.get('jobs_scraped', 0)}")
        print(f"Jobs scored: {result.get('jobs_scored', 0)}")
        print(f"Jobs filtered: {result.get('jobs_filtered', 0)}")
        print(f"Jobs analyzed: {result.get('jobs_analyzed', 0)}")
        print(
            "Applications attempted:",
            result.get("applications_attempted", 0),
        )
        print("Emails sent:", result.get("emails_sent", 0))
        print("Report:", result.get("report_path", "Not generated"))
        print("Errors:", len(result.get("errors", [])))

    else:
        start_scheduler(dry_run=dry_run)


if __name__ == "__main__":
    main()
