
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from application.browser_engine import browser_session
from application.lever_adapter import LeverAdapter


HTML = """
<!DOCTYPE html>
<html>
<head><title>Lever Local Application</title></head>
<body>
    <h1>AI Engineer Application</h1>

    <form action="/submit" method="post">
        <label for="full_name">Full name</label>
        <input id="full_name" name="full_name">

        <label for="email">Email</label>
        <input id="email" name="email" type="email">

        <label for="location">Location</label>
        <input id="location" name="location">

        <label for="experience">Experience</label>
        <textarea id="experience" name="experience"></textarea>

        <button type="submit">Submit Application</button>
    </form>
</body>
</html>
"""

submission_count = 0


class LocalHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(HTML.encode("utf-8"))

    def do_POST(self):
        global submission_count
        submission_count += 1

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Submission received")

    def log_message(self, format, *args):
        pass


def test_lever_end_to_end_preparation_without_submission():
    global submission_count
    submission_count = 0

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        LocalHandler,
    )

    thread = Thread(
        target=server.serve_forever,
        daemon=True,
    )
    thread.start()

    try:
        url = f"http://127.0.0.1:{server.server_port}/application"

        profile = {
            "personal_info": {
                "name": "Test Candidate",
                "email": "candidate@example.com",
                "location": "Hyderabad",
            }
        }

        job = {
            "title": "AI Engineer",
            "company": "Local Test Company",
            "job_url": url,
        }

        adapter = LeverAdapter()

        with browser_session(headless=True) as page:
            result = adapter.prepare(page, profile, job)

            assert page.locator("form").count() == 1

            assert result["portal"] == "lever"
            assert result["submission_performed"] is False

            mapping = result["field_mapping"]

            assert mapping["mapped_count"] == 3
            assert mapping["missing_count"] == 0
            assert mapping["manual_review_count"] == 1
            assert mapping["ready_for_review"] is False

            mapped_values = {
                item["field"]: item["value"]
                for item in mapping["fields"]
                if item["status"] == "mapped"
            }

            assert mapped_values["name"] == "Test Candidate"
            assert mapped_values["email"] == "candidate@example.com"
            assert mapped_values["location"] == "Hyderabad"

            experience_field = next(
                item
                for item in mapping["fields"]
                if item["field"] == "experience"
            )

            assert experience_field["status"] == "manual_review"

            # Verify that no form fields were filled.
            assert page.locator("#full_name").input_value() == ""
            assert page.locator("#email").input_value() == ""
            assert page.locator("#location").input_value() == ""
            assert page.locator("#experience").input_value() == ""

        assert submission_count == 0

    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
