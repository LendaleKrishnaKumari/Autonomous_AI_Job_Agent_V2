
"""
Playwright-based scraper for JavaScript-rendered job listings.

Uses the existing safe browser lifecycle.
Does not submit applications or interact with application forms.
"""

import logging
from urllib.parse import urljoin

from application.browser_engine import browser_session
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

class PlaywrightJobScraper(BaseScraper):
    """Extract JavaScript-rendered job listings."""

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
        source_name="PlaywrightHTML",
        selectors=None,
        headless=True,
        wait_selector=None,
        timeout=15000,
    ):
        super().__init__(source_name)

        if not _validate_http_url(listing_url):
            raise ValueError("A valid HTTP or HTTPS listing URL is required.")

        self.listing_url = listing_url
        self.selectors = {
            **self.DEFAULT_SELECTORS,
            **(selectors or {}),
        }
        self.headless = headless
        self.wait_selector = (
            wait_selector or self.selectors["listing"]
        )
        self.timeout = timeout

    @staticmethod
    def _extract_text(element, selector):
        if not selector:
            return None

        found = element.query_selector(selector)

        if found is None:
            return None

        return " ".join(found.inner_text().split())

    def _scrape_raw(self):
        """Load a JavaScript page and extract rendered job cards."""

        logger.info(
            "Starting Playwright job scraping: %s",
            self.listing_url,
        )

        with browser_session(headless=self.headless) as page:
            page.set_default_timeout(self.timeout)

            page.goto(
                self.listing_url,
                wait_until="domcontentloaded",
            )

            page.wait_for_selector(
                self.wait_selector,
                state="attached",
                timeout=self.timeout,
            )

            listings = page.query_selector_all(
                self.selectors["listing"]
            )

            raw_jobs = []

            for listing in listings:
                title = self._extract_text(
                    listing, self.selectors["title"]
                )

                url_element = listing.query_selector(
                    self.selectors["url"]
                )

                job_url = None

                if url_element is not None:
                    href = url_element.get_attribute("href")
                    job_url = _safe_job_url(self.listing_url, href)

                if not job_url and title:
                    title_element = listing.query_selector(
                        self.selectors["title"]
                    )

                    if title_element is not None:
                        if title_element.evaluate(
                            "(element) => element.tagName.toLowerCase() === 'a'"
                        ):
                            link = title_element
                        else:
                            link = title_element.query_selector("a")

                        if link is not None:
                            href = link.get_attribute("href")
                            job_url = _safe_job_url(self.listing_url, href)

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
            "%s returned %d rendered listings",
            self.source_name,
            len(raw_jobs),
        )

        return raw_jobs
