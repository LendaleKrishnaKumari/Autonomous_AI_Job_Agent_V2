
import pytest
import requests

from scrapers.arbeitnow_scraper import ArbeitnowScraper
from scrapers.remotive_scraper import RemotiveScraper
from scrapers.youth4work_scraper import Youth4workScraper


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


# ---------------- ARBEITNOW PAGINATION TESTS ----------------

def test_arbeitnow_fetches_multiple_pages_and_deduplicates(
    monkeypatch,
):
    from config import settings

    monkeypatch.setattr(settings, "ARBEITNOW_MAX_PAGES", 3)

    job_one = {
        "title": "Python Developer",
        "company_name": "Company A",
        "url": "https://example.com/job/1",
        "description": "Python role",
    }
    job_two = {
        "title": "ML Engineer",
        "company_name": "Company B",
        "url": "https://example.com/job/2",
        "description": "ML role",
    }

    responses = {
        1: {
            "data": [job_one],
            "meta": {"current_page": 1, "last_page": 2},
        },
        2: {
            "data": [job_one, job_two],
            "meta": {"current_page": 2, "last_page": 2},
        },
    }
    requested_pages = []

    def mock_get(*args, **kwargs):
        page = kwargs["params"]["page"]
        requested_pages.append(page)
        return MockResponse(responses[page])

    monkeypatch.setattr(
        "scrapers.arbeitnow_scraper.requests.get",
        mock_get,
    )

    jobs = ArbeitnowScraper().scrape_jobs()

    assert requested_pages == [1, 2]
    assert len(jobs) == 2
    assert {job["job_url"] for job in jobs} == {
        "https://example.com/job/1",
        "https://example.com/job/2",
    }


def test_arbeitnow_respects_configured_page_limit(monkeypatch):
    from config import settings

    monkeypatch.setattr(settings, "ARBEITNOW_MAX_PAGES", 2)
    requested_pages = []

    def mock_get(*args, **kwargs):
        page = kwargs["params"]["page"]
        requested_pages.append(page)
        return MockResponse({
            "data": [{
                "title": f"Developer {page}",
                "company_name": "Example",
                "url": f"https://example.com/job/{page}",
                "description": "Development role",
            }],
            "meta": {"current_page": page, "last_page": 8},
        })

    monkeypatch.setattr(
        "scrapers.arbeitnow_scraper.requests.get",
        mock_get,
    )

    jobs = ArbeitnowScraper().scrape_jobs()

    assert requested_pages == [1, 2]
    assert len(jobs) == 2


def test_arbeitnow_stops_on_empty_page(monkeypatch):
    from config import settings

    monkeypatch.setattr(settings, "ARBEITNOW_MAX_PAGES", 5)
    requested_pages = []

    def mock_get(*args, **kwargs):
        page = kwargs["params"]["page"]
        requested_pages.append(page)

        return MockResponse({
            "data": [],
            "meta": {"current_page": page, "last_page": 5},
        })

    monkeypatch.setattr(
        "scrapers.arbeitnow_scraper.requests.get",
        mock_get,
    )

    jobs = ArbeitnowScraper().scrape_jobs()

    assert jobs == []
    assert requested_pages == [1]


def test_arbeitnow_retains_results_if_later_page_fails(monkeypatch):
    import requests
    from config import settings

    monkeypatch.setattr(settings, "ARBEITNOW_MAX_PAGES", 3)
    requested_pages = []

    def mock_get(*args, **kwargs):
        page = kwargs["params"]["page"]
        requested_pages.append(page)

        if page == 2:
            raise requests.exceptions.Timeout("simulated timeout")

        return MockResponse({
            "data": [{
                "title": "Python Developer",
                "company_name": "Example",
                "url": "https://example.com/job/1",
                "description": "Python role",
            }],
            "meta": {"current_page": 1, "last_page": 3},
        })

    monkeypatch.setattr(
        "scrapers.arbeitnow_scraper.requests.get",
        mock_get,
    )

    jobs = ArbeitnowScraper().scrape_jobs()

    assert requested_pages == [1, 2]
    assert len(jobs) == 1
    assert jobs[0]["title"] == "Python Developer"


# ---------------- YOUTH4WORK TESTS ----------------

def test_youth4work_normalization():
    scraper = Youth4workScraper()

    job = scraper.normalize_job({
        "title": "Python Developer",
        "company": "Example India",
        "city": "Hyderabad",
        "url": "https://example.com/youth4work/1",
        "type": "full-time",
        "skills": "Python, SQL",
        "experienceYears": 1,
        "posted": "2026-12-01",
        "government": False,
    })

    assert job["title"] == "Python Developer"
    assert job["company"] == "Example India"
    assert job["location"] == "Hyderabad"
    assert job["source"] == "Youth4work"
    assert job["employment_type"] == "full-time"
    assert job["salary"] == "Not specified"
    assert "Python, SQL" in job["description"]
    assert "Experience: 1 years" in job["description"]
    assert "2026-12-01" in job["description"]
    assert "Government job: False" in job["description"]
    assert job["job_hash"]


def test_youth4work_pagination_and_duplicate_removal(monkeypatch):
    responses = [
        MockResponse({
            "results": [
                {
                    "title": "Python Developer",
                    "company": "Company A",
                    "city": "Hyderabad",
                    "url": "https://example.com/youth/1",
                }
            ],
            "hasMore": True,
        }),
        MockResponse({
            "results": [
                {
                    "title": "Python Developer",
                    "company": "Company A",
                    "city": "Hyderabad",
                    "url": "https://example.com/youth/1",
                },
                {
                    "title": "AI Engineer",
                    "company": "Company B",
                    "city": "Hyderabad",
                    "url": "https://example.com/youth/2",
                },
            ],
            "hasMore": False,
        }),
    ]
    payloads = []

    def mock_post(url, **kwargs):
        payloads.append(kwargs["json"])
        return responses.pop(0)

    monkeypatch.setattr(
        "scrapers.youth4work_scraper.requests.post",
        mock_post,
    )

    scraper = Youth4workScraper(
        queries=["Python"],
        cities=["Hyderabad"],
        job_types=["full-time"],
        max_pages=3,
        max_requests=10,
    )

    jobs = scraper.scrape_jobs()

    assert len(jobs) == 2
    assert [payload["page"] for payload in payloads] == [1, 2]
    assert all(payload["query"] == "Python" for payload in payloads)
    assert all(payload["city"] == "Hyderabad" for payload in payloads)


def test_youth4work_stops_when_has_more_is_false(monkeypatch):
    calls = []

    def mock_post(url, **kwargs):
        calls.append(kwargs["json"])
        return MockResponse({
            "results": [
                {
                    "title": "Data Analyst",
                    "company": "Company A",
                    "city": "Hyderabad",
                    "url": "https://example.com/youth/3",
                }
            ],
            "hasMore": False,
        })

    monkeypatch.setattr(
        "scrapers.youth4work_scraper.requests.post",
        mock_post,
    )

    scraper = Youth4workScraper(
        queries=["Data"],
        cities=["Hyderabad"],
        job_types=["full-time"],
        max_pages=5,
        max_requests=10,
    )

    jobs = scraper.scrape_jobs()

    assert len(jobs) == 1
    assert len(calls) == 1


def test_youth4work_respects_maximum_request_limit(monkeypatch):
    calls = []

    def mock_post(url, **kwargs):
        calls.append(kwargs["json"])
        page = kwargs["json"]["page"]
        return MockResponse({
            "results": [
                {
                    "title": f"Python Developer {page}",
                    "company": "Company A",
                    "city": "Hyderabad",
                    "url": f"https://example.com/youth/page-{page}",
                }
            ],
            "hasMore": True,
        })

    monkeypatch.setattr(
        "scrapers.youth4work_scraper.requests.post",
        mock_post,
    )

    scraper = Youth4workScraper(
        queries=["Python"],
        cities=["Hyderabad"],
        job_types=["full-time"],
        max_pages=5,
        max_requests=2,
    )

    scraper.scrape_jobs()

    assert len(calls) == 2
    assert [item["page"] for item in calls] == [1, 2]


def test_youth4work_preserves_results_after_later_page_timeout(monkeypatch):
    calls = []

    def mock_post(url, **kwargs):
        calls.append(kwargs["json"])

        if kwargs["json"]["page"] == 1:
            return MockResponse({
                "results": [
                    {
                        "title": "Python Developer",
                        "company": "Company A",
                        "city": "Hyderabad",
                        "url": "https://example.com/youth/4",
                    }
                ],
                "hasMore": True,
            })

        raise requests.exceptions.Timeout("Request timed out")

    monkeypatch.setattr(
        "scrapers.youth4work_scraper.requests.post",
        mock_post,
    )

    scraper = Youth4workScraper(
        queries=["Python"],
        cities=["Hyderabad"],
        job_types=["full-time"],
        max_pages=3,
        max_requests=10,
    )

    jobs = scraper.scrape_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == "Python Developer"
    assert len(calls) == 2


def test_youth4work_invalid_response_returns_empty_list(monkeypatch):
    monkeypatch.setattr(
        "scrapers.youth4work_scraper.requests.post",
        lambda *args, **kwargs: MockResponse([]),
    )

    scraper = Youth4workScraper(
        queries=["Python"],
        cities=["Hyderabad"],
        job_types=["full-time"],
        max_pages=1,
        max_requests=1,
    )

    assert scraper.scrape_jobs() == []

def test_youth4work_distributes_requests_across_cities(monkeypatch):
    calls = []

    def mock_post(url, **kwargs):
        payload = kwargs["json"]
        calls.append(payload)
        return MockResponse({
            "results": [
                {
                    "title": "Python Developer",
                    "company": "Company A",
                    "city": payload["city"],
                    "url": f"https://example.com/{payload['city']}",
                }
            ],
            "hasMore": False,
        })

    monkeypatch.setattr(
        "scrapers.youth4work_scraper.requests.post",
        mock_post,
    )

    scraper = Youth4workScraper(
        queries=["Python", "AI"],
        cities=["Hyderabad", "Bengaluru"],
        job_types=["full-time", "internship"],
        max_pages=1,
        max_requests=2,
    )

    scraper.scrape_jobs()

    assert [item["city"] for item in calls] == [
        "Hyderabad",
        "Bengaluru",
    ]


def test_youth4work_failed_attempts_count_toward_request_limit(monkeypatch):
    calls = []

    def mock_post(url, **kwargs):
        calls.append(kwargs["json"])
        raise requests.exceptions.Timeout("Simulated timeout")

    monkeypatch.setattr(
        "scrapers.youth4work_scraper.requests.post",
        mock_post,
    )

    scraper = Youth4workScraper(
        queries=["Python"],
        cities=["Hyderabad", "Bengaluru", "Chennai"],
        job_types=["full-time"],
        max_pages=1,
        max_requests=2,
    )

    assert scraper.scrape_jobs() == []
    assert len(calls) == 2
    assert [item["city"] for item in calls] == [
        "Hyderabad",
        "Bengaluru",
    ]
