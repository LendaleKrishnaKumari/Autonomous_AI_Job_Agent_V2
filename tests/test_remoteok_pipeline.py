"""
Automated tests for the RemoteOK -> SQLite pipeline.
"""

from unittest.mock import patch

from tools.remoteok_pipeline import run_remoteok_pipeline


def test_new_jobs_inserted():
    """Verify that new jobs are inserted successfully."""

    mock_jobs = [
        {
            "job_hash": "hash_001",
            "title": "Python Developer",
            "company": "Test Company",
            "location": "Remote",
            "job_url": "https://example.com/job/1",
            "source": "RemoteOK",
            "description": "Python development role",
            "employment_type": "Full-time",
            "salary": "Not specified",
        },
        {
            "job_hash": "hash_002",
            "title": "AI Engineer",
            "company": "AI Test Company",
            "location": "Remote",
            "job_url": "https://example.com/job/2",
            "source": "RemoteOK",
            "description": "AI engineering role",
            "employment_type": "Full-time",
            "salary": "Not specified",
        },
    ]

    with patch(
        "tools.remoteok_pipeline.init_db"
    ), patch(
        "tools.remoteok_pipeline.start_run",
        return_value=1,
    ), patch(
        "tools.remoteok_pipeline.RemoteOKScraper"
    ) as mock_scraper, patch(
        "tools.remoteok_pipeline.get_job_by_hash",
        return_value=None,
    ), patch(
        "tools.remoteok_pipeline.insert_job",
        return_value=101,
    ) as mock_insert, patch(
        "tools.remoteok_pipeline.update_job_last_seen"
    ) as mock_update, patch(
        "tools.remoteok_pipeline.finish_run"
    ) as mock_finish:

        mock_scraper.return_value.scrape_jobs.return_value = mock_jobs

        results = run_remoteok_pipeline()

        # Validate pipeline statistics
        assert results["jobs_scraped"] == 2
        assert results["jobs_inserted"] == 2
        assert results["jobs_existing"] == 0
        assert results["jobs_failed"] == 0

        # Validate database interactions
        assert mock_insert.call_count == 2
        assert mock_update.call_count == 0

        mock_finish.assert_called_once()

    print("[PASS] New jobs inserted successfully")

def test_duplicate_jobs_skipped():
    """Verify that existing jobs are not inserted again."""

    mock_jobs = [
        {
            "job_hash": "hash_001",
            "title": "Python Developer",
            "company": "Test Company",
            "location": "Remote",
            "job_url": "https://example.com/job/1",
            "source": "RemoteOK",
            "description": "Python development role",
            "employment_type": "Full-time",
            "salary": "Not specified",
        },
        {
            "job_hash": "hash_002",
            "title": "AI Engineer",
            "company": "AI Test Company",
            "location": "Remote",
            "job_url": "https://example.com/job/2",
            "source": "RemoteOK",
            "description": "AI engineering role",
            "employment_type": "Full-time",
            "salary": "Not specified",
        },
    ]

    with patch(
        "tools.remoteok_pipeline.init_db"
    ), patch(
        "tools.remoteok_pipeline.start_run",
        return_value=2,
    ), patch(
        "tools.remoteok_pipeline.RemoteOKScraper"
    ) as mock_scraper, patch(
        "tools.remoteok_pipeline.get_job_by_hash",
        return_value={"id": 1},
    ), patch(
        "tools.remoteok_pipeline.insert_job"
    ) as mock_insert, patch(
        "tools.remoteok_pipeline.update_job_last_seen"
    ) as mock_update, patch(
        "tools.remoteok_pipeline.finish_run"
    ) as mock_finish:

        mock_scraper.return_value.scrape_jobs.return_value = mock_jobs

        results = run_remoteok_pipeline()

        assert results["jobs_scraped"] == 2
        assert results["jobs_inserted"] == 0
        assert results["jobs_existing"] == 2
        assert results["jobs_failed"] == 0

        assert mock_insert.call_count == 0
        assert mock_update.call_count == 2

        mock_finish.assert_called_once()

    print("[PASS] Duplicate jobs correctly skipped")

def test_job_processing_failure():
    """Verify that the pipeline handles individual job processing failures."""

    mock_jobs = [
        {
            "job_hash": "hash_001",
            "title": "Python Developer",
            "company": "Test Company",
            "location": "Remote",
            "job_url": "https://example.com/job/1",
            "source": "RemoteOK",
            "description": "Python development role",
            "employment_type": "Full-time",
            "salary": "Not specified",
        },
        {
            "job_hash": "hash_002",
            "title": "AI Engineer",
            "company": "AI Test Company",
            "location": "Remote",
            "job_url": "https://example.com/job/2",
            "source": "RemoteOK",
            "description": "AI engineering role",
            "employment_type": "Full-time",
            "salary": "Not specified",
        },
    ]

    with patch(
        "tools.remoteok_pipeline.init_db"
    ), patch(
        "tools.remoteok_pipeline.start_run",
        return_value=3,
    ), patch(
        "tools.remoteok_pipeline.RemoteOKScraper"
    ) as mock_scraper, patch(
        "tools.remoteok_pipeline.get_job_by_hash",
        return_value=None,
    ), patch(
        "tools.remoteok_pipeline.insert_job",
        side_effect=[Exception("Database error"), 102],
    ) as mock_insert, patch(
        "tools.remoteok_pipeline.update_job_last_seen"
    ) as mock_update, patch(
        "tools.remoteok_pipeline.finish_run"
    ) as mock_finish:

        mock_scraper.return_value.scrape_jobs.return_value = mock_jobs

        results = run_remoteok_pipeline()

        # Validate statistics
        assert results["jobs_scraped"] == 2
        assert results["jobs_inserted"] == 1
        assert results["jobs_existing"] == 0
        assert results["jobs_failed"] == 1

        # Validate database interactions
        assert mock_insert.call_count == 2
        assert mock_update.call_count == 0

        mock_finish.assert_called_once()

    print("[PASS] Job processing failure handled correctly")

def test_scraper_failure():
    """Verify that the pipeline handles scraper-level failures."""

    with patch(
        "tools.remoteok_pipeline.init_db"
    ), patch(
        "tools.remoteok_pipeline.start_run",
        return_value=4,
    ), patch(
        "tools.remoteok_pipeline.RemoteOKScraper"
    ) as mock_scraper, patch(
        "tools.remoteok_pipeline.finish_run"
    ) as mock_finish:

        mock_scraper.return_value.scrape_jobs.side_effect = Exception(
            "Simulated API error"
        )

        results = run_remoteok_pipeline()

        # Validate statistics
        assert results["jobs_scraped"] == 0
        assert results["jobs_inserted"] == 0
        assert results["jobs_existing"] == 0
        assert results["jobs_failed"] == 0

        # Verify run is marked as failed
        mock_finish.assert_called_once()

        finish_args = mock_finish.call_args.kwargs

        assert finish_args["status"] == "failed"
        assert finish_args["error_message"] == "Simulated API error"

    print("[PASS] Scraper failure handled correctly")

def test_empty_scraper_response():
    """Verify that the pipeline handles an empty job list."""

    with patch(
        "tools.remoteok_pipeline.init_db"
    ), patch(
        "tools.remoteok_pipeline.start_run",
        return_value=5,
    ), patch(
        "tools.remoteok_pipeline.RemoteOKScraper"
    ) as mock_scraper, patch(
        "tools.remoteok_pipeline.finish_run"
    ) as mock_finish:

        mock_scraper.return_value.scrape_jobs.return_value = []

        results = run_remoteok_pipeline()

        # Validate statistics
        assert results["jobs_scraped"] == 0
        assert results["jobs_inserted"] == 0
        assert results["jobs_existing"] == 0
        assert results["jobs_failed"] == 0

        # Verify run completed successfully
        mock_finish.assert_called_once()

        finish_args = mock_finish.call_args.kwargs
        assert finish_args["status"] == "completed"
        assert finish_args["jobs_scraped"] == 0

    print("[PASS] Empty scraper response handled correctly")

def test_concurrent_duplicate_handling():
    """Verify that concurrent duplicate insertion is handled correctly."""

    mock_jobs = [
        {
            "job_hash": "hash_001",
            "title": "Python Developer",
            "company": "Test Company",
            "location": "Remote",
            "job_url": "https://example.com/job/1",
            "source": "RemoteOK",
            "description": "Python development role",
            "employment_type": "Full-time",
            "salary": "Not specified",
        }
    ]

    with patch(
        "tools.remoteok_pipeline.init_db"
    ), patch(
        "tools.remoteok_pipeline.start_run",
        return_value=6,
    ), patch(
        "tools.remoteok_pipeline.RemoteOKScraper"
    ) as mock_scraper, patch(
        "tools.remoteok_pipeline.get_job_by_hash",
        return_value=None,
    ), patch(
        "tools.remoteok_pipeline.insert_job",
        return_value=None,
    ) as mock_insert, patch(
        "tools.remoteok_pipeline.update_job_last_seen"
    ) as mock_update, patch(
        "tools.remoteok_pipeline.finish_run"
    ) as mock_finish:

        mock_scraper.return_value.scrape_jobs.return_value = mock_jobs

        results = run_remoteok_pipeline()

        # Validate statistics
        assert results["jobs_scraped"] == 1
        assert results["jobs_inserted"] == 0
        assert results["jobs_existing"] == 1
        assert results["jobs_failed"] == 0

        # Validate database interactions
        mock_insert.assert_called_once()
        mock_update.assert_called_once_with("hash_001")

        mock_finish.assert_called_once()

    print("[PASS] Concurrent duplicate handling verified")


if __name__ == "__main__":
    test_new_jobs_inserted()
    test_duplicate_jobs_skipped()
    test_job_processing_failure()
    test_scraper_failure()
    test_empty_scraper_response()
    test_concurrent_duplicate_handling()
    print("\nAll RemoteOK pipeline tests passed!")
