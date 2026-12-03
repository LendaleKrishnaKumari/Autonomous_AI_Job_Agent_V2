
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from scrapers.playwright_job_scraper import PlaywrightJobScraper
import pytest

from scrapers.playwright_job_scraper import (
    PlaywrightJobScraper,
    _safe_job_url,
    _validate_http_url,
)

HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Dynamic Job Listings</title>
    <script>
        document.addEventListener("DOMContentLoaded", () => {
            setTimeout(() => {
                const container = document.getElementById("jobs");

                container.innerHTML = `
                    <div class="job-listing">
                        <h2 class="job-title">AI Engineer</h2>
                        <span class="company">Tech Innovations</span>
                        <span class="location">Hyderabad</span>
                        <a class="job-link" href="/jobs/ai-engineer">
                            View Job
                        </a>
                        <p class="description">
                            Build machine learning applications.
                        </p>
                        <span class="employment-type">Full-time</span>
                        <span class="salary">Not specified</span>
                    </div>

                    <div class="job-listing">
                        <h2 class="job-title">Python Developer</h2>
                        <span class="company">Software Labs</span>
                        <span class="location">Remote</span>
                        <a class="job-link" href="/jobs/python-developer">
                            View Job
                        </a>
                    </div>
                `;
            }, 300);
        });
    </script>
</head>
<body>
    <h1>Available Jobs</h1>
    <div id="jobs"></div>
</body>
</html>
"""


class DynamicJobHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(HTML.encode("utf-8"))

    def log_message(self, format, *args):
        pass


def start_test_server():
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        DynamicJobHandler,
    )

    thread = Thread(
        target=server.serve_forever,
        daemon=True,
    )
    thread.start()

    return server, thread


def test_playwright_scraper_extracts_dynamic_jobs():
    server, thread = start_test_server()

    try:
        url = f"http://127.0.0.1:{server.server_port}/jobs"

        scraper = PlaywrightJobScraper(
            listing_url=url,
            source_name="DynamicTestPortal",
            headless=True,
        )

        jobs = scraper.scrape_jobs()

        assert len(jobs) == 2

        first_job = jobs[0]

        assert first_job["title"] == "AI Engineer"
        assert first_job["company"] == "Tech Innovations"
        assert first_job["location"] == "Hyderabad"
        assert first_job["job_url"] == (
            f"{url.rsplit('/', 1)[0]}/jobs/ai-engineer"
        )
        assert first_job["source"] == "DynamicTestPortal"
        assert len(first_job["job_hash"]) == 64

    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_playwright_scraper_handles_missing_optional_fields():
    server, thread = start_test_server()

    try:
        url = f"http://127.0.0.1:{server.server_port}/jobs"

        scraper = PlaywrightJobScraper(url)

        jobs = scraper.scrape_jobs()

        assert len(jobs) == 2
        assert jobs[1]["title"] == "Python Developer"
        assert jobs[1]["company"] == "Software Labs"
        assert jobs[1]["salary"] == "Not specified"

    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_playwright_scraper_rejects_invalid_url():
    try:
        PlaywrightJobScraper("invalid-url")
        assert False, "Expected ValueError"
    except ValueError as error:
        assert "valid HTTP or HTTPS" in str(error)
