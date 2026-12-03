
"""
Remotive job scraper.

Fetches remote job listings from the Remotive public API
and converts them into the standardized job format.
"""

import logging

import requests

from scrapers.base_scraper import BaseScraper


logger = logging.getLogger(__name__)


class RemotiveScraper(BaseScraper):
    """Scraper for Remotive public job listings API."""

    API_URL = "https://remotive.com/api/remote-jobs"

    def __init__(self):
        super().__init__("Remotive")

        self.headers = {
            "User-Agent": "AutonomousAIJobApplicationAgent/1.0"
        }

    def _scrape_raw(self):
        """Fetch remote job listings from Remotive."""

        logger.info("Fetching jobs from Remotive API")

        try:
            response = requests.get(
                self.API_URL,
                headers=self.headers,
                params={"limit": 100},
                timeout=20,
            )

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                raise ValueError(
                    "Unexpected Remotive API response format"
                )

            raw_jobs = data.get("jobs", [])

            if not isinstance(raw_jobs, list):
                raise ValueError(
                    "Remotive jobs field is not a list"
                )

            logger.info(
                "Remotive returned %d raw listings",
                len(raw_jobs),
            )

            return raw_jobs

        except requests.exceptions.Timeout:
            logger.error("Remotive API request timed out")
            return []

        except requests.exceptions.RequestException as error:
            logger.error(
                "Remotive API request failed: %s",
                error,
            )
            return []

        except ValueError as error:
            logger.error(
                "Remotive response parsing failed: %s",
                error,
            )
            return []

    def normalize_job(self, raw_job):
        """Map Remotive fields to the common job format."""

        tags = raw_job.get("tags", [])

        if isinstance(tags, list):
            tags_text = ", ".join(
                str(tag) for tag in tags
            )
        else:
            tags_text = str(tags) if tags else ""

        description = raw_job.get("description") or ""

        if tags_text:
            description = (
                f"{description}\n\nSkills/Tags: {tags_text}"
            )

        salary = (
            raw_job.get("salary")
            or "Not specified"
        )

        mapped_job = {
            "title": raw_job.get("title"),
            "company": raw_job.get("company_name"),
            "location": raw_job.get("candidate_required_location"),
            "job_url": raw_job.get("url"),
            "description": description,
            "employment_type": raw_job.get("job_type"),
            "salary": salary,
        }

        return super().normalize_job(mapped_job)
