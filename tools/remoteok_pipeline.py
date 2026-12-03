"""
RemoteOK -> SQLite integration pipeline.

Fetches jobs from RemoteOK, normalizes them, deduplicates them,
and stores them in the SQLite database.
"""

import logging

from scrapers.remoteok_scraper import RemoteOKScraper
from database.db_manager import (
    init_db,
    start_run,
    finish_run,
    get_job_by_hash,
    insert_job,
    update_job_last_seen,
)

logger = logging.getLogger(__name__)


def run_remoteok_pipeline():
    """Execute the RemoteOK scraping and database storage pipeline."""

    init_db()
    run_id = start_run()

    stats = {
        "jobs_scraped": 0,
        "jobs_inserted": 0,
        "jobs_existing": 0,
        "jobs_failed": 0,
    }

    try:
        scraper = RemoteOKScraper()
        jobs = scraper.scrape_jobs()

        stats["jobs_scraped"] = len(jobs)

        logger.info("Processing %d normalized jobs", len(jobs))

        for job in jobs:
            try:
                existing_job = get_job_by_hash(job["job_hash"])

                if existing_job:
                    update_job_last_seen(job["job_hash"])
                    stats["jobs_existing"] += 1
                    continue

                inserted_id = insert_job(job)

                if inserted_id is not None:
                    stats["jobs_inserted"] += 1
                else:
                    # Handles a duplicate inserted concurrently.
                    update_job_last_seen(job["job_hash"])
                    stats["jobs_existing"] += 1

            except Exception:
                stats["jobs_failed"] += 1
                logger.exception(
                    "Failed to process job: %s",
                    job.get("title", "Unknown title"),
                )

        finish_run(
            run_id,
            status="completed",
            jobs_scraped=stats["jobs_scraped"],
            jobs_filtered=stats["jobs_existing"],
            error_message=(
                f"{stats['jobs_failed']} job processing failures"
                if stats["jobs_failed"]
                else None
            ),
        )

    except Exception as error:
        logger.exception("RemoteOK pipeline failed")

        finish_run(
            run_id,
            status="failed",
            jobs_scraped=stats["jobs_scraped"],
            error_message=str(error),
        )

    return stats


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    results = run_remoteok_pipeline()

    print("\n" + "=" * 50)
    print("REMOTEOK PIPELINE RESULTS")
    print("=" * 50)
    print(f"Jobs scraped   : {results['jobs_scraped']}")
    print(f"Jobs inserted  : {results['jobs_inserted']}")
    print(f"Jobs existing  : {results['jobs_existing']}")
    print(f"Jobs failed    : {results['jobs_failed']}")
    print("=" * 50)
