
"""
RemoteOK job scraper.

Fetches job listings from the RemoteOK public API
and converts them into our standardized job format.
"""

import logging
import requests

from scrapers.base_scraper import BaseScraper


logger = logging.getLogger(__name__)


class RemoteOKScraper(BaseScraper):
    """Scraper for RemoteOK public job listings API."""

    API_URL = "https://remoteok.com/api"

    def __init__(self):
        super().__init__("RemoteOK")

        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }

    # ------------------------------------------------------
    # API FETCHING
    # ------------------------------------------------------

    def _scrape_raw(self):
        """Fetch raw job listings from RemoteOK."""

        logger.info("Fetching jobs from RemoteOK API")

        try:
            response = requests.get(
                self.API_URL,
                headers=self.headers,
                timeout=20,
            )

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, list):
                raise ValueError("Unexpected API response format")

            # The first item may contain API metadata rather than a job.
            raw_jobs = data[1:] if data else []

            logger.info(
                "RemoteOK returned %d raw listings",
                len(raw_jobs),
            )

            return raw_jobs

        except requests.exceptions.Timeout:
            logger.error("RemoteOK API request timed out")
            return []

        except requests.exceptions.RequestException as error:
            logger.error("RemoteOK API request failed: %s", error)
            return []

        except ValueError as error:
            logger.error("RemoteOK response parsing failed: %s", error)
            return []

    # ------------------------------------------------------
    # SOURCE-SPECIFIC DATA MAPPING
    # ------------------------------------------------------

    def normalize_job(self, raw_job):
        """Map RemoteOK fields to the BaseScraper format."""

        tags = raw_job.get("tags", [])

        if isinstance(tags, list):
            tags_text = ", ".join(str(tag) for tag in tags)
        else:
            tags_text = str(tags) if tags else ""

        description = raw_job.get("description") or ""

        if tags_text:
            description = (
                f"{description}\n\nSkills/Tags: {tags_text}"
            )

        salary_min = raw_job.get("salary_min")
        salary_max = raw_job.get("salary_max")

        salary = "Not specified"

        if salary_min and salary_max:
            salary = f"{salary_min} - {salary_max}"
        elif salary_min:
            salary = str(salary_min)
        elif salary_max:
            salary = str(salary_max)

        mapped_job = {
            "title": raw_job.get("position"),
            "company": raw_job.get("company"),
            "location": raw_job.get("location"),
            "job_url": raw_job.get("url"),
            "description": description,
            "employment_type": raw_job.get("employment_type"),
            "salary": salary,
        }

        return super().normalize_job(mapped_job)
