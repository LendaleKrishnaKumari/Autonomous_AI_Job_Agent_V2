
import logging

from config.settings import (
    HTML_JOB_LISTING_URL,
    HTML_JOB_SELECTORS,
    PLAYWRIGHT_JOB_LISTING_URL,
    PLAYWRIGHT_JOB_SELECTORS,
    YOUTH4WORK_ENABLED,
    YOUTH4WORK_QUERIES,
    YOUTH4WORK_CITIES,
    YOUTH4WORK_TYPES,
    YOUTH4WORK_MAX_PAGES,
    YOUTH4WORK_MAX_REQUESTS,
)

from scrapers.remoteok_scraper import RemoteOKScraper
from scrapers.arbeitnow_scraper import ArbeitnowScraper
from scrapers.remotive_scraper import RemotiveScraper
from scrapers.youth4work_scraper import Youth4workScraper
from scrapers.html_job_scraper import HTMLJobScraper
from scrapers.playwright_job_scraper import PlaywrightJobScraper

logger = logging.getLogger(__name__)


def scrape_jobs_node(state: dict) -> dict:
    """Fetch jobs independently from all configured portals."""

    scrapers = [
        ("RemoteOK", RemoteOKScraper),
        ("Arbeitnow", ArbeitnowScraper),
        ("Remotive", RemotiveScraper),
    ]

    if YOUTH4WORK_ENABLED:
        scrapers.append((
            "Youth4work",
            lambda: Youth4workScraper(
                queries=YOUTH4WORK_QUERIES,
                cities=YOUTH4WORK_CITIES,
                job_types=YOUTH4WORK_TYPES,
                max_pages=YOUTH4WORK_MAX_PAGES,
                max_requests=YOUTH4WORK_MAX_REQUESTS,
            ),
        ))

    if HTML_JOB_LISTING_URL:
        scrapers.append((
            "StaticHTML",
            lambda: HTMLJobScraper(
                listing_url=HTML_JOB_LISTING_URL,
                source_name="StaticHTML",
                selectors=HTML_JOB_SELECTORS or None,
            ),
        ))

    if PLAYWRIGHT_JOB_LISTING_URL:
        scrapers.append((
            "PlaywrightHTML",
            lambda: PlaywrightJobScraper(
                listing_url=PLAYWRIGHT_JOB_LISTING_URL,
                source_name="PlaywrightHTML",
                selectors=PLAYWRIGHT_JOB_SELECTORS or None,
            ),
        ))

    all_jobs = []
    warnings = list(state.get("warnings", []))
    errors = list(state.get("errors", []))

    for portal_name, scraper_factory in scrapers:
        try:
            scraper = scraper_factory()
            jobs = scraper.scrape_jobs() or []

            if not isinstance(jobs, list):
                raise TypeError(
                    f"{portal_name} returned an invalid result."
                )

            if not jobs:
                warnings.append(
                    f"{portal_name} scraper returned no job listings."
                )
                logger.warning("%s returned no jobs", portal_name)
                continue

            all_jobs.extend(jobs)
            logger.info(
                "%s retrieved %d jobs", portal_name, len(jobs)
            )

        except Exception as error:
            errors.append(
                f"{portal_name} scraping failed: {error}"
            )
            logger.exception("%s scraper failed", portal_name)

    # Deduplicate jobs using their hash or URL.
    unique_jobs = []
    seen_jobs = set()

    for job in all_jobs:
        job_hash = job.get("job_hash")
        job_url = job.get("job_url") or job.get("url")
        unique_key = job_hash or job_url

        if unique_key:
            if unique_key in seen_jobs:
                continue
            seen_jobs.add(unique_key)

        unique_jobs.append(job)

    logger.info(
        "Total unique jobs collected: %d", len(unique_jobs)
    )

    return {
        "raw_jobs": unique_jobs,
        "jobs_scraped": len(unique_jobs),
        "warnings": warnings,
        "errors": errors,
    }
