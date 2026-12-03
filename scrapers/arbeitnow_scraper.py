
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
        """Fetch job listings from Arbeitnow."""

        logger.info("Fetching jobs from Arbeitnow API")

        try:
            response = requests.get(
                self.API_URL,
                headers=self.headers,
                params={"page": 1},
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

            logger.info(
                "Arbeitnow returned %d raw listings",
                len(raw_jobs),
            )

            return raw_jobs

        except requests.exceptions.Timeout:
            logger.error("Arbeitnow API request timed out")
            return []

        except requests.exceptions.RequestException as error:
            logger.error(
                "Arbeitnow API request failed: %s",
                error,
            )
            return []

        except ValueError as error:
            logger.error(
                "Arbeitnow response parsing failed: %s",
                error,
            )
            return []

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
