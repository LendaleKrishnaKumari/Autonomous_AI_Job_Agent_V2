
"""
Base scraper for the Autonomous AI Job Application Agent.

Provides:
- Common scraper interface
- Job data normalization
- Job URL hashing using SHA-256
- Validation
- Error isolation
"""

import hashlib
import logging
from abc import ABC, abstractmethod


logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """Base class shared by all job portal scrapers."""

    def __init__(self, source_name):
        self.source_name = source_name

    # ------------------------------------------------------
    # HASH GENERATION
    # ------------------------------------------------------

    @staticmethod
    def generate_job_hash(job_url):
        """Generate a unique SHA-256 hash from a job URL."""

        if not job_url:
            raise ValueError("Job URL is required to generate a hash")

        normalized_url = str(job_url).strip()

        return hashlib.sha256(
            normalized_url.encode("utf-8")
        ).hexdigest()

    # ------------------------------------------------------
    # DATA NORMALIZATION
    # ------------------------------------------------------

    @staticmethod
    def clean_text(value):
        """Normalize text by removing excess whitespace."""

        if value is None:
            return None

        text = str(value).strip()

        if not text:
            return None

        return " ".join(text.split())

    def normalize_job(self, raw_job):
        """Convert portal-specific job data into a standard format."""

        title = self.clean_text(
            raw_job.get("title")
            or raw_job.get("job_title")
        )

        job_url = self.clean_text(
            raw_job.get("job_url")
            or raw_job.get("url")
        )

        if not title:
            raise ValueError("Job title is missing")

        if not job_url:
            raise ValueError("Job URL is missing")

        employment_type = raw_job.get("employment_type")

        if isinstance(employment_type, list):
            employment_type = ", ".join(
                str(item) for item in employment_type
            )

        normalized_job = {
            "job_hash": self.generate_job_hash(job_url),
            "title": title,
            "company": self.clean_text(raw_job.get("company")),
            "location": self.clean_text(raw_job.get("location")),
            "job_url": job_url,
            "source": self.source_name,
            "description": self.clean_text(
                raw_job.get("description")
            ),
            "employment_type": self.clean_text(employment_type),
            "salary": self.clean_text(raw_job.get("salary"))
                or "Not specified",
        }

        return normalized_job

    # ------------------------------------------------------
    # SCRAPING INTERFACE
    # ------------------------------------------------------

    @abstractmethod
    def _scrape_raw(self):
        """
        Implement portal-specific scraping in child classes.

        Returns:
            List of raw job dictionaries.
        """
        pass

    def scrape_jobs(self):
        """
        Run the scraper and normalize all job listings.

        Individual job failures are isolated.
        Scraper-level failures return an empty list.
        """

        logger.info("Starting scraper: %s", self.source_name)

        try:
            raw_jobs = self._scrape_raw()

            if not raw_jobs:
                logger.warning(
                    "No raw jobs returned from %s",
                    self.source_name
                )
                return []

            normalized_jobs = []

            for index, raw_job in enumerate(raw_jobs, start=1):
                try:
                    normalized_job = self.normalize_job(raw_job)
                    normalized_jobs.append(normalized_job)

                except (ValueError, TypeError, AttributeError) as error:
                    logger.warning(
                        "Skipping invalid job %s from %s: %s",
                        index,
                        self.source_name,
                        error,
                    )

            logger.info(
                "%s completed: %s valid jobs",
                self.source_name,
                len(normalized_jobs),
            )

            return normalized_jobs

        except Exception:
            logger.exception(
                "Scraper failed: %s",
                self.source_name
            )
            return []
