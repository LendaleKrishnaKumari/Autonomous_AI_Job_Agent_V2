
import requests

from scrapers.html_job_scraper import HTMLJobScraper
import pytest

from scrapers.html_job_scraper import (
    HTMLJobScraper,
    _safe_job_url,
    _validate_http_url,
)

SAMPLE_HTML = """
<html>
    <body>
        <div class="job-listing">
            <h2 class="job-title">Python Developer</h2>
            <span class="company">Tech Solutions</span>
            <span class="location">Hyderabad</span>
            <a class="job-link" href="/jobs/python-developer">Apply</a>
            <p class="description">Develop Python applications.</p>
            <span class="employment-type">Full-time</span>
            <span class="salary">Not disclosed</span>
        </div>

        <div class="job-listing">
            <h2 class="job-title">Data Analyst</h2>
            <span class="company">DataWorks</span>
            <span class="location">Remote</span>
            <a class="job-link" href="https://example.com/jobs/data-analyst">
                Apply
            </a>
        </div>
    </body>
</html>
"""


class MockResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        return None


def test_scraper_extracts_and_normalizes_jobs(monkeypatch):
    def mock_get(*args, **kwargs):
        return MockResponse(SAMPLE_HTML)

    monkeypatch.setattr(requests, "get", mock_get)

    scraper = HTMLJobScraper(
        "https://example.com/jobs",
        source_name="TestPortal",
    )

    jobs = scraper.scrape_jobs()

    assert len(jobs) == 2

    first_job = jobs[0]

    assert first_job["title"] == "Python Developer"
    assert first_job["company"] == "Tech Solutions"
    assert first_job["location"] == "Hyderabad"
    assert first_job["job_url"] == (
        "https://example.com/jobs/python-developer"
    )
    assert first_job["source"] == "TestPortal"
    assert len(first_job["job_hash"]) == 64


def test_scraper_handles_missing_optional_fields(monkeypatch):
    html = """
    <div class="job-listing">
        <h2 class="job-title">Python Developer</h2>
        <a class="job-link" href="/jobs/python">Apply</a>
    </div>
    """

    monkeypatch.setattr(
        requests,
        "get",
        lambda *args, **kwargs: MockResponse(html),
    )

    scraper = HTMLJobScraper("https://example.com/jobs")
    jobs = scraper.scrape_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == "Python Developer"
    assert jobs[0]["company"] is None
    assert jobs[0]["location"] is None


def test_scraper_skips_jobs_without_required_fields(monkeypatch):
    html = """
    <div class="job-listing">
        <span class="company">Missing Title</span>
        <a class="job-link" href="/jobs/invalid">Apply</a>
    </div>
    """

    monkeypatch.setattr(
        requests,
        "get",
        lambda *args, **kwargs: MockResponse(html),
    )

    scraper = HTMLJobScraper("https://example.com/jobs")

    assert scraper.scrape_jobs() == []


def test_scraper_handles_empty_html(monkeypatch):
    monkeypatch.setattr(
        requests,
        "get",
        lambda *args, **kwargs: MockResponse("<html></html>"),
    )

    scraper = HTMLJobScraper("https://example.com/jobs")

    assert scraper.scrape_jobs() == []


def test_scraper_handles_http_errors(monkeypatch):
    def mock_get(*args, **kwargs):
        response = MockResponse("")
        response.raise_for_status = lambda: (
            (_ for _ in ()).throw(
                requests.exceptions.HTTPError("404 Not Found")
            )
        )
        return response

    monkeypatch.setattr(requests, "get", mock_get)

    scraper = HTMLJobScraper("https://example.com/jobs")

    assert scraper.scrape_jobs() == []


def test_scraper_rejects_invalid_url():
    try:
        HTMLJobScraper("invalid-url")
        assert False, "Expected ValueError"
    except ValueError as error:
        assert "valid HTTP or HTTPS" in str(error)


def test_scraper_supports_custom_selectors(monkeypatch):
    html = """
    <article class="listing">
        <h3 class="position">AI Engineer</h3>
        <a class="details" href="/jobs/ai-engineer">Details</a>
    </article>
    """

    monkeypatch.setattr(
        requests,
        "get",
        lambda *args, **kwargs: MockResponse(html),
    )

    scraper = HTMLJobScraper(
        "https://example.com/jobs",
        selectors={
            "listing": "article.listing",
            "title": ".position",
            "url": "a.details",
        },
    )

    jobs = scraper.scrape_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == "AI Engineer"
    assert jobs[0]["job_url"] == (
        "https://example.com/jobs/ai-engineer"
    )


@pytest.mark.parametrize(
    "url",
    [
        "invalid-url",
        "ftp://example.com/jobs",
        "https:///jobs",
        "http://",
        "",
    ],
)
def test_scraper_rejects_malformed_listing_urls(url):
    with pytest.raises(ValueError):
        HTMLJobScraper(url)


@pytest.mark.parametrize(
    "href",
    [
        "javascript:alert(1)",
        "data:text/html,test",
        "file:///etc/passwd",
    ],
)
def test_scraper_rejects_unsafe_job_links(href):
    assert _safe_job_url("https://example.com/jobs", href) is None


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/jobs",
        "http://example.com/jobs",
    ],
)
def test_scraper_accepts_valid_http_listing_urls(url):
    assert _validate_http_url(url) is True