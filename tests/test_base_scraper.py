
"""
Unit tests for BaseScraper.

Tests:
- Hash generation
- Text cleaning
- Job normalization
- Required field validation
- Invalid job handling
- Scraper error handling
- Empty result handling
"""

from scrapers.base_scraper import BaseScraper


# ==========================================================
# MOCK SCRAPER
# ==========================================================

class MockScraper(BaseScraper):
    """Mock scraper used for testing the BaseScraper."""

    def __init__(self, jobs=None, should_fail=False):
        super().__init__("MockSource")
        self.jobs = jobs or []
        self.should_fail = should_fail

    def _scrape_raw(self):
        if self.should_fail:
            raise RuntimeError("Simulated scraping failure")

        return self.jobs


# ==========================================================
# TESTS
# ==========================================================

def test_hash_generation():
    """Verify consistent job hash generation."""

    url = "https://example.com/job/123"

    hash_1 = BaseScraper.generate_job_hash(url)
    hash_2 = BaseScraper.generate_job_hash(url)

    assert hash_1 == hash_2
    assert len(hash_1) == 64

    print("[PASS] Hash generation")


def test_text_cleaning():
    """Verify whitespace normalization."""

    cleaned = BaseScraper.clean_text(
        "   Python    Machine Learning   Engineer   "
    )

    assert cleaned == "Python Machine Learning Engineer"
    assert BaseScraper.clean_text(None) is None
    assert BaseScraper.clean_text("   ") is None

    print("[PASS] Text cleaning")


def test_job_normalization():
    """Verify raw job data is normalized."""

    scraper = MockScraper()

    raw_job = {
        "title": "  AI Engineer  ",
        "company": "  Test Company ",
        "location": " Hyderabad, India ",
        "url": "https://example.com/job/456",
        "description": " Build AI applications ",
        "employment_type": ["Full-time", "Internship"],
        "salary": "  5-8 LPA ",
    }

    normalized = scraper.normalize_job(raw_job)

    assert normalized["title"] == "AI Engineer"
    assert normalized["company"] == "Test Company"
    assert normalized["location"] == "Hyderabad, India"
    assert normalized["job_url"] == "https://example.com/job/456"
    assert normalized["source"] == "MockSource"
    assert normalized["description"] == "Build AI applications"
    assert normalized["employment_type"] == "Full-time, Internship"
    assert normalized["salary"] == "5-8 LPA"
    assert len(normalized["job_hash"]) == 64

    print("[PASS] Job normalization")


def test_missing_salary():
    """Verify missing salary receives default value."""

    scraper = MockScraper()

    raw_job = {
        "title": "Data Analyst",
        "url": "https://example.com/job/789",
    }

    normalized = scraper.normalize_job(raw_job)

    assert normalized["salary"] == "Not specified"
    assert normalized["company"] is None
    assert normalized["location"] is None

    print("[PASS] Missing optional fields handling")


def test_missing_title():
    """Verify jobs without titles are rejected."""

    scraper = MockScraper()

    raw_job = {
        "company": "Test Company",
        "url": "https://example.com/job/001",
    }

    try:
        scraper.normalize_job(raw_job)
        assert False, "Expected ValueError for missing title"

    except ValueError:
        print("[PASS] Missing title validation")


def test_missing_url():
    """Verify jobs without URLs are rejected."""

    scraper = MockScraper()

    raw_job = {
        "title": "AI Engineer",
        "company": "Test Company",
    }

    try:
        scraper.normalize_job(raw_job)
        assert False, "Expected ValueError for missing URL"

    except ValueError:
        print("[PASS] Missing URL validation")


def test_scrape_jobs():
    """Verify scraping and normalization pipeline."""

    jobs = [
        {
            "title": "AI Engineer",
            "company": "Company A",
            "url": "https://example.com/job/1",
        },
        {
            "title": "Data Analyst",
            "company": "Company B",
            "url": "https://example.com/job/2",
        },
    ]

    scraper = MockScraper(jobs=jobs)

    result = scraper.scrape_jobs()

    assert len(result) == 2
    assert result[0]["title"] == "AI Engineer"
    assert result[1]["title"] == "Data Analyst"

    print("[PASS] Scrape and normalize pipeline")


def test_invalid_job_skipping():
    """Verify invalid records are skipped without affecting valid jobs."""

    jobs = [
        {
            "title": "Valid Job",
            "url": "https://example.com/job/valid",
        },
        {
            "company": "Invalid Job - Missing Title",
            "url": "https://example.com/job/invalid",
        },
        {
            "title": "Another Valid Job",
            "url": "https://example.com/job/valid2",
        },
    ]

    scraper = MockScraper(jobs=jobs)

    result = scraper.scrape_jobs()

    assert len(result) == 2
    assert result[0]["title"] == "Valid Job"
    assert result[1]["title"] == "Another Valid Job"

    print("[PASS] Invalid job skipping")


def test_scraper_failure():
    """Verify scraper-level errors are handled gracefully."""

    scraper = MockScraper(should_fail=True)

    result = scraper.scrape_jobs()

    assert result == []

    print("[PASS] Scraper error handling")


def test_empty_results():
    """Verify empty scraping results are handled."""

    scraper = MockScraper(jobs=[])

    result = scraper.scrape_jobs()

    assert result == []

    print("[PASS] Empty results handling")


# ==========================================================
# TEST RUNNER
# ==========================================================

def run_all_tests():
    print("=" * 50)
    print("BASE SCRAPER TESTS")
    print("=" * 50)

    test_hash_generation()
    test_text_cleaning()
    test_job_normalization()
    test_missing_salary()
    test_missing_title()
    test_missing_url()
    test_scrape_jobs()
    test_invalid_job_skipping()
    test_scraper_failure()
    test_empty_results()

    print("\nAll base scraper tests passed!")


if __name__ == "__main__":
    run_all_tests()
