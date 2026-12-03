
import pytest

from scrapers.arbeitnow_scraper import ArbeitnowScraper
from scrapers.remotive_scraper import RemotiveScraper


class MockResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


# ---------------- ARBEITNOW TESTS ----------------

def test_arbeitnow_api_success(monkeypatch):
    sample = {
        "data": [
            {
                "title": "Python Developer",
                "company_name": "Example Company",
                "location": "Remote",
                "url": "https://example.com/job/1",
                "description": "<p>Python development</p>",
                "tags": ["Python", "Django"],
                "remote": True,
            }
        ]
    }

    monkeypatch.setattr(
        "scrapers.arbeitnow_scraper.requests.get",
        lambda *args, **kwargs: MockResponse(sample),
    )

    jobs = ArbeitnowScraper().scrape_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == "Python Developer"
    assert jobs[0]["company"] == "Example Company"
    assert jobs[0]["source"] == "Arbeitnow"


def test_arbeitnow_html_description_cleaning():
    scraper = ArbeitnowScraper()

    result = scraper.clean_description(
        "<p>Python &amp; Django Developer</p>"
    )

    assert result == "Python & Django Developer"


def test_arbeitnow_normalization():
    scraper = ArbeitnowScraper()

    job = scraper.normalize_job({
        "title": "Python Engineer",
        "company_name": "ABC",
        "location": "Remote",
        "url": "https://example.com/arbeitnow/1",
        "description": "<p>Python role</p>",
        "tags": ["Python"],
        "remote": True,
    })

    assert job["title"] == "Python Engineer"
    assert job["company"] == "ABC"
    assert job["source"] == "Arbeitnow"
    assert job["job_hash"]
    assert "Python" in job["description"]


def test_arbeitnow_invalid_response(monkeypatch):
    monkeypatch.setattr(
        "scrapers.arbeitnow_scraper.requests.get",
        lambda *args, **kwargs: MockResponse([]),
    )

    jobs = ArbeitnowScraper().scrape_jobs()

    assert jobs == []


# ---------------- REMOTIVE TESTS ----------------

def test_remotive_api_success(monkeypatch):
    sample = {
        "jobs": [
            {
                "title": "Machine Learning Engineer",
                "company_name": "Example AI",
                "candidate_required_location": "Worldwide",
                "url": "https://example.com/remotive/1",
                "description": "ML development",
                "job_type": "full_time",
                "salary": "$50000",
                "tags": ["Python", "ML"],
            }
        ]
    }

    monkeypatch.setattr(
        "scrapers.remotive_scraper.requests.get",
        lambda *args, **kwargs: MockResponse(sample),
    )

    jobs = RemotiveScraper().scrape_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == "Machine Learning Engineer"
    assert jobs[0]["company"] == "Example AI"
    assert jobs[0]["source"] == "Remotive"


def test_remotive_normalization():
    scraper = RemotiveScraper()

    job = scraper.normalize_job({
        "title": "Python Developer",
        "company_name": "XYZ",
        "candidate_required_location": "Worldwide",
        "url": "https://example.com/remotive/2",
        "description": "Python development",
        "job_type": "full_time",
        "salary": "$60000",
        "tags": ["Python", "Django"],
    })

    assert job["title"] == "Python Developer"
    assert job["company"] == "XYZ"
    assert job["location"] == "Worldwide"
    assert job["source"] == "Remotive"
    assert job["salary"] == "$60000"
    assert job["job_hash"]


def test_remotive_invalid_response(monkeypatch):
    monkeypatch.setattr(
        "scrapers.remotive_scraper.requests.get",
        lambda *args, **kwargs: MockResponse([]),
    )

    jobs = RemotiveScraper().scrape_jobs()

    assert jobs == []


def test_remotive_missing_title():
    scraper = RemotiveScraper()

    with pytest.raises(ValueError):
        scraper.normalize_job({
            "company_name": "Example",
            "url": "https://example.com/job",
        })
