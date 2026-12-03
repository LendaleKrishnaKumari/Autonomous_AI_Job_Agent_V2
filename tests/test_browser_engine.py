
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from application.browser_engine import (
    browser_session,
    inspect_application_page,
)


HTML = """
<!DOCTYPE html>
<html>
<head><title>Local Application Form</title></head>
<body>
    <h1>Python Developer Application</h1>
    <form action="/submit" method="post">
        <input name="full_name" placeholder="Full name">
        <input name="email" type="email" placeholder="Email">
        <textarea name="experience"></textarea>
        <button type="submit">Submit Application</button>
    </form>
</body>
</html>
"""


class LocalHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(HTML.encode("utf-8"))

    def log_message(self, format, *args):
        pass


def test_browser_inspects_local_application_form():
    server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        url = f"http://127.0.0.1:{server.server_port}/application"

        with browser_session(headless=True) as page:
            result = inspect_application_page(page, url)

            assert page.locator("h1").inner_text() == (
                "Python Developer Application"
            )
            assert page.locator("input").count() == 2
            assert page.locator("textarea").count() == 1

            assert result["forms_found"] == 1
            assert result["input_count"] == 2
            assert result["button_count"] == 1
            assert result["submission_performed"] is False

    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
