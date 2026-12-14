
"""
Arbeitnow job scraper.

Fetches public job listings from the Arbeitnow API
and converts them into the standardized job format.
"""

import html
import logging
import re

import requests

from scrapers.base_scraper import BaseScraper


logger = logging.getLogger(__name__)


class ArbeitnowScraper(BaseScraper):
    """Scraper for the Arbeitnow public job board API."""

    API_URL = "https://www.arbeitnow.com/api/job-board-api"

    def __init__(self):
        super().__init__("Arbeitnow")

        self.headers = {
            "User-Agent": "AutonomousAIJobApplicationAgent/1.0"
        }

    def _scrape_raw(self):
        """Fetch a bounded number of pages from Arbeitnow."""

        from config import settings

        max_pages = settings.ARBEITNOW_MAX_PAGES
        logger.info(
            "Fetching jobs from Arbeitnow API (maximum %d pages)",
            max_pages,
        )

        all_jobs = []
        seen_jobs = set()

        for page in range(1, max_pages + 1):
            try:
                response = requests.get(
                    self.API_URL,
                    headers=self.headers,
                    params={"page": page},
                    timeout=20,
                )
                response.raise_for_status()
                data = response.json()

                if not isinstance(data, dict):
                    raise ValueError(
                        "Unexpected Arbeitnow API response format"
                    )

                raw_jobs = data.get("data", [])
                if not isinstance(raw_jobs, list):
                    raise ValueError(
                        "Arbeitnow jobs field is not a list"
                    )

                if not raw_jobs:
                    logger.info(
                        "Arbeitnow page %d is empty; stopping pagination",
                        page,
                    )
                    break

                for job in raw_jobs:
                    if not isinstance(job, dict):
                        continue

                    identity = (
                        job.get("url")
                        or job.get("slug")
                    )

                    if identity:
                        identity = str(identity).strip()
                        if identity in seen_jobs:
                            continue
                        seen_jobs.add(identity)

                    all_jobs.append(job)

                logger.info(
                    "Arbeitnow page %d returned %d listings",
                    page,
                    len(raw_jobs),
                )

                links = data.get("links")
                meta = data.get("meta")

                has_next = None
                if isinstance(links, dict) and "next" in links:
                    has_next = bool(links.get("next"))
                elif isinstance(meta, dict):
                    current_page = meta.get("current_page")
                    last_page = meta.get("last_page")
                    if current_page is not None and last_page is not None:
                        try:
                            has_next = int(current_page) < int(last_page)
                        except (TypeError, ValueError):
                            has_next = None

                # Older/minimal responses may omit pagination metadata.
                # Stop safely rather than guessing that more pages exist.
                if has_next is not True:
                    break

            except requests.exceptions.Timeout:
                logger.error(
                    "Arbeitnow page %d timed out; retaining earlier results",
                    page,
                )
                break

            except requests.exceptions.RequestException as error:
                logger.error(
                    "Arbeitnow page %d request failed: %s; retaining earlier results",
                    page,
                    error,
                )
                break

            except ValueError as error:
                logger.error(
                    "Arbeitnow page %d response parsing failed: %s",
                    page,
                    error,
                )
                break

        logger.info(
            "Arbeitnow returned %d unique raw listings across %d page(s)",
            len(all_jobs),
            page if all_jobs else 0,
        )
        return all_jobs

    @staticmethod
    def clean_description(value):
        """Remove HTML markup and decode HTML entities."""

        if not value:
            return ""

        text = html.unescape(str(value))
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)

        return text.strip()

    def normalize_job(self, raw_job):
        """Map Arbeitnow fields to the common job format."""

        tags = raw_job.get("tags", [])

        if isinstance(tags, list):
            tags_text = ", ".join(
                str(tag) for tag in tags
            )
        else:
            tags_text = str(tags) if tags else ""

        description = self.clean_description(
            raw_job.get("description")
        )

        if tags_text:
            description = (
                f"{description}\n\nSkills/Tags: {tags_text}"
            )

        location = raw_job.get("location")

        if not location and raw_job.get("remote"):
            location = "Remote"

        mapped_job = {
            "title": raw_job.get("title"),
            "company": raw_job.get("company_name"),
            "location": location,
            "job_url": raw_job.get("url"),
            "description": description,
            "employment_type": raw_job.get("job_types"),
            "salary": "Not specified",
        }

        return super().normalize_job(mapped_job)
