"""
Youth4work public job API scraper.

Fetches India-focused job listings using bounded pagination.
"""

import logging
import os

import requests

from scrapers.base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class Youth4workScraper(BaseScraper):
    """Scraper for the Youth4work public job search API."""

    API_URL = (
        "https://mcp.youth4work.com/api/v1/public/tools/search_jobs"
    )

    def __init__(
        self,
        queries=None,
        cities=None,
        job_types=None,
        max_pages=None,
        max_requests=None,
    ):
        super().__init__("Youth4work")

        self.queries = queries or self._env_list(
            "YOUTH4WORK_QUERIES",
            "Python,Machine Learning,AI,Data Analyst",
        )
        self.cities = cities or self._env_list(
            "YOUTH4WORK_CITIES",
            "Hyderabad,Bengaluru,Chennai,Pune,Mumbai,Delhi",
        )
        self.job_types = job_types or self._env_list(
            "YOUTH4WORK_TYPES",
            "full-time,internship,work-from-home",
        )

        self.max_pages = self._bounded_int(
            max_pages
            if max_pages is not None
            else os.getenv("YOUTH4WORK_MAX_PAGES", "2"),
            default=2,
            minimum=1,
            maximum=5,
        )
        self.max_requests = self._bounded_int(
            max_requests
            if max_requests is not None
            else os.getenv("YOUTH4WORK_MAX_REQUESTS", "12"),
            default=12,
            minimum=1,
            maximum=30,
        )

        self.headers = {
            "User-Agent": "AutonomousAIJobApplicationAgent/1.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _env_list(name, default):
        value = os.getenv(name, default)
        return [
            item.strip()
            for item in value.split(",")
            if item.strip()
        ]

    @staticmethod
    def _bounded_int(value, default, minimum, maximum):
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            parsed = default

        return max(minimum, min(parsed, maximum))

    def _scrape_raw(self):
        """Fetch jobs using a bounded set of search combinations."""

        raw_jobs = []
        seen_urls = set()
        request_count = 0

        combinations = [
            (query, city, job_type)
            for query in self.queries
            for job_type in self.job_types
            for city in self.cities
        ]

        logger.info(
            "Starting Youth4work search across %d combinations",
            len(combinations),
        )

        for query, city, job_type in combinations:
            if request_count >= self.max_requests:
                break

            for page in range(1, self.max_pages + 1):
                if request_count >= self.max_requests:
                    break

                payload = {
                    "query": query,
                    "city": city,
                    "type": job_type,
                    "page": page,
                }

                try:
                    # Count every attempt, including timeouts and connection failures.
                    request_count += 1
                    response = requests.post(
                        self.API_URL,
                        headers=self.headers,
                        json=payload,
                        timeout=20,
                    )
                    response.raise_for_status()

                    data = response.json()

                    if not isinstance(data, dict):
                        raise ValueError(
                            "Unexpected Youth4work response format"
                        )

                    results = data.get("results", [])

                    if not isinstance(results, list):
                        raise ValueError(
                            "Youth4work results field is not a list"
                        )

                    for job in results:
                        if not isinstance(job, dict):
                            continue

                        url = str(job.get("url") or "").strip()
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            raw_jobs.append(job)

                    if not results or not data.get("hasMore", False):
                        break

                except requests.exceptions.Timeout:
                    logger.warning(
                        "Youth4work timed out for %s / %s / %s page %s",
                        query, city, job_type, page,
                    )
                    break

                except requests.exceptions.RequestException as error:
                    logger.warning(
                        "Youth4work request failed: %s", error
                    )
                    break

                except ValueError as error:
                    logger.warning(
                        "Youth4work response parsing failed: %s",
                        error,
                    )
                    break

        logger.info(
            "Youth4work fetched %d unique jobs using %d requests",
            len(raw_jobs),
            request_count,
        )

        return raw_jobs

    def normalize_job(self, raw_job):
        """Convert Youth4work fields to the common job format."""

        skills = raw_job.get("skills") or ""
        experience = raw_job.get("experienceYears") or ""
        posted = raw_job.get("posted") or ""
        government = raw_job.get("government")

        details = []

        if skills:
            details.append(f"Skills: {skills}")
        if experience:
            details.append(f"Experience: {experience} years")
        if posted:
            details.append(f"Posted: {posted}")
        if government is not None:
            details.append(f"Government job: {government}")

        description = "\n".join(details)

        mapped_job = {
            "title": raw_job.get("title"),
            "company": raw_job.get("company"),
            "location": raw_job.get("city"),
            "job_url": raw_job.get("url"),
            "description": description,
            "employment_type": raw_job.get("type"),
            "salary": "Not specified",
        }

        return super().normalize_job(mapped_job)
