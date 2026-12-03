
"""
Unit tests for RemoteOKScraper.

Tests:
- Successful API response
- API metadata removal
- API request failure
- Timeout handling
- Invalid response format
- RemoteOK job field mapping
- Salary mapping
- Tags mapping
- Invalid job handling
"""

from unittest.mock import Mock, patch

import requests

from scrapers.remoteok_scraper import RemoteOKScraper


# ==========================================================
# TEST API RESPONSE
# ==========================================================

def sample_job():
    return {
        "position": "Machine Learning Engineer",
        "company": "Example AI",
        "location": "Remote",
        "url": "https://remoteok.com/jobs/123",
        "description": "Develop machine learning applications.",
        "tags": ["Python", "Machine Learning", "AI"],
        "salary_min": 50000,
        "salary_max": 80000,
        "employment_type": "Full-time",
    }


# ==========================================================
# TESTS
# ==========================================================

def test_successful_api_response():
    """Verify successful API response processing."""

    mock_response = Mock()
    mock_response.json.return_value = [
        {"legal": "API metadata"},
        sample_job(),
    ]

    with patch(
        "scrapers.remoteok_scraper.requests.get",
        return_value=mock_response,
    ):
        scraper = RemoteOKScraper()
        jobs = scraper._scrape_raw()

    mock_response.raise_for_status.assert_called_once()
    assert len(jobs) == 1
    assert jobs[0]["position"] == "Machine Learning Engineer"

    print("[PASS] Successful API response")


def test_api_metadata_removal():
    """Verify metadata entry is excluded from job listings."""

    mock_response = Mock()
    mock_response.json.return_value = [
        {"legal": "API metadata"},
        sample_job(),
        sample_job(),
    ]

    with patch(
        "scrapers.remoteok_scraper.requests.get",
        return_value=mock_response,
    ):
        scraper = RemoteOKScraper()
        jobs = scraper._scrape_raw()

    assert len(jobs) == 2
    assert all("position" in job for job in jobs)

    print("[PASS] API metadata removal")


def test_api_request_failure():
    """Verify HTTP errors are handled gracefully."""

    with patch(
        "scrapers.remoteok_scraper.requests.get",
        side_effect=requests.exceptions.RequestException(
            "Simulated API error"
        ),
    ):
        scraper = RemoteOKScraper()
        jobs = scraper._scrape_raw()

    assert jobs == []

    print("[PASS] API request failure handling")


def test_timeout_handling():
    """Verify request timeouts are handled gracefully."""

    with patch(
        "scrapers.remoteok_scraper.requests.get",
        side_effect=requests.exceptions.Timeout(
            "Simulated timeout"
        ),
    ):
        scraper = RemoteOKScraper()
        jobs = scraper._scrape_raw()

    assert jobs == []

    print("[PASS] Timeout handling")


def test_invalid_response_format():
    """Verify non-list API response is rejected."""

    mock_response = Mock()
    mock_response.json.return_value = {
        "unexpected": "response"
    }

    with patch(
        "scrapers.remoteok_scraper.requests.get",
        return_value=mock_response,
    ):
        scraper = RemoteOKScraper()
        jobs = scraper._scrape_raw()

    assert jobs == []

    print("[PASS] Invalid response format handling")


def test_job_field_mapping():
    """Verify RemoteOK fields map to standardized fields."""

    scraper = RemoteOKScraper()
    normalized = scraper.normalize_job(sample_job())

    assert normalized["title"] == "Machine Learning Engineer"
    assert normalized["company"] == "Example AI"
    assert normalized["location"] == "Remote"
    assert normalized["job_url"] == "https://remoteok.com/jobs/123"
    assert normalized["source"] == "RemoteOK"
    assert normalized["employment_type"] == "Full-time"

    print("[PASS] Job field mapping")


def test_salary_mapping():
    """Verify salary fields are mapped correctly."""

    scraper = RemoteOKScraper()
    normalized = scraper.normalize_job(sample_job())

    assert normalized["salary"] == "50000 - 80000"

    print("[PASS] Salary mapping")


def test_tags_in_description():
    """Verify job tags are included in description."""

    scraper = RemoteOKScraper()
    normalized = scraper.normalize_job(sample_job())

    assert "Python" in normalized["description"]
    assert "Machine Learning" in normalized["description"]
    assert "AI" in normalized["description"]

    print("[PASS] Tags in description")


def test_missing_salary():
    """Verify missing salary values use the default."""

    job = sample_job()
    job["salary_min"] = None
    job["salary_max"] = None

    scraper = RemoteOKScraper()
    normalized = scraper.normalize_job(job)

    assert normalized["salary"] == "Not specified"

    print("[PASS] Missing salary handling")


def test_full_scraping_pipeline():
    """Verify API fetch -> normalization -> standardized output."""

    mock_response = Mock()
    mock_response.json.return_value = [
        {"legal": "API metadata"},
        sample_job(),
    ]

    with patch(
        "scrapers.remoteok_scraper.requests.get",
        return_value=mock_response,
    ):
        scraper = RemoteOKScraper()
        jobs = scraper.scrape_jobs()

    assert len(jobs) == 1
    assert jobs[0]["title"] == "Machine Learning Engineer"
    assert jobs[0]["source"] == "RemoteOK"
    assert len(jobs[0]["job_hash"]) == 64

    print("[PASS] Full scraping pipeline")


# ==========================================================
# TEST RUNNER
# ==========================================================

def run_all_tests():
    print("=" * 50)
    print("REMOTEOK SCRAPER TESTS")
    print("=" * 50)

    test_successful_api_response()
    test_api_metadata_removal()
    test_api_request_failure()
    test_timeout_handling()
    test_invalid_response_format()
    test_job_field_mapping()
    test_salary_mapping()
    test_tags_in_description()
    test_missing_salary()
    test_full_scraping_pipeline()

    print("\nAll RemoteOK scraper tests passed!")


if __name__ == "__main__":
    run_all_tests()
