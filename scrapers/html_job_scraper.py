
"""
Configurable static HTML job scraper.

Uses Requests to fetch HTML pages and BeautifulSoup to parse
job listings. All results are normalized through BaseScraper.
"""

import logging
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from scrapers.base_scraper import BaseScraper
from urllib.parse import urljoin, urlparse


logger = logging.getLogger(__name__)

def _validate_http_url(url):
    """Validate that a URL uses HTTP or HTTPS and has a hostname."""
    if not isinstance(url, str):
        return False

    parsed = urlparse(url)

    return (
        parsed.scheme in ("http", "https")
        and bool(parsed.netloc)
        and bool(parsed.hostname)
    )


def _safe_job_url(base_url, href):
    """Resolve a job link and reject unsupported URL schemes."""
    if not href:
        return None

    resolved = urljoin(base_url, href)
    parsed = urlparse(resolved)

    if parsed.scheme not in ("http", "https"):
        return None

    if not parsed.netloc or not parsed.hostname:
        return None

    return resolved

class HTMLJobScraper(BaseScraper):
    """Scrape job listings from configurable static HTML pages."""

    DEFAULT_SELECTORS = {
        "listing": ".job-listing",
        "title": ".job-title",
        "company": ".company",
        "location": ".location",
        "url": "a.job-link",
        "description": ".description",
        "employment_type": ".employment-type",
        "salary": ".salary",
    }

    def __init__(
        self,
        listing_url,
        source_name="StaticHTML",
        selectors=None,
        timeout=20,
    ):
        super().__init__(source_name)

        if not _validate_http_url(listing_url):
            raise ValueError("A valid HTTP or HTTPS listing URL is required.")

        self.listing_url = listing_url
        self.timeout = timeout
        self.selectors = {
            **self.DEFAULT_SELECTORS,
            **(selectors or {}),
        }

        self.headers = {
            "User-Agent": "AutonomousAIJobApplicationAgent/1.0"
        }

    @staticmethod
    def _extract_text(element, selector):
        """Extract normalized text from a matching child element."""
        if not selector:
            return None

        found = element.select_one(selector)

        if found is None:
            return None

        return " ".join(found.get_text(" ", strip=True).split())

    def _scrape_raw(self):
        """Fetch and parse job listings from a static HTML page."""

        logger.info("Fetching static HTML jobs from %s", self.listing_url)

        response = requests.get(
            self.listing_url,
            headers=self.headers,
            timeout=self.timeout,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        listing_selector = self.selectors["listing"]
        listings = soup.select(listing_selector)

        raw_jobs = []

        for listing in listings:
            title = self._extract_text(
                listing, self.selectors["title"]
            )

            url_element = listing.select_one(
                self.selectors["url"]
            )

            job_url = None
            if url_element is not None:
                href = url_element.get("href")
                if href:
                    job_url = _safe_job_url(self.listing_url, href)

            if not job_url and title:
                title_element = listing.select_one(
                    self.selectors["title"]
                )
                if title_element is not None:
                    link = (
                        title_element
                        if title_element.name == "a"
                        else title_element.find("a")
                    )
                    if link and link.get("href"):
                        job_url = _safe_job_url(
                            self.listing_url,
                            link["href"],
                        )

            raw_jobs.append({
                "title": title,
                "company": self._extract_text(
                    listing, self.selectors["company"]
                ),
                "location": self._extract_text(
                    listing, self.selectors["location"]
                ),
                "job_url": job_url,
                "description": self._extract_text(
                    listing, self.selectors["description"]
                ),
                "employment_type": self._extract_text(
                    listing, self.selectors["employment_type"]
                ),
                "salary": self._extract_text(
                    listing, self.selectors["salary"]
                ),
            })

        logger.info(
            "%s returned %d HTML listings",
            self.source_name,
            len(raw_jobs),
        )

        return raw_jobs
