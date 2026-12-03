
"""Safe Playwright browser lifecycle management."""

from contextlib import contextmanager

from playwright.sync_api import sync_playwright


@contextmanager
def browser_session(headless=True):
    """Launch Chromium and guarantee browser cleanup."""
    playwright = sync_playwright().start()
    browser = None

    try:
        browser = playwright.chromium.launch(headless=headless)
        context = browser.new_context(
            accept_downloads=False,
            java_script_enabled=True,
        )
        page = context.new_page()
        page.set_default_timeout(10000)

        yield page

    finally:
        if browser is not None:
            browser.close()
        playwright.stop()


def inspect_application_page(page, url):
    """Inspect a job page without submitting forms or uploading files."""
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise ValueError("A valid HTTP or HTTPS URL is required.")

    page.goto(url, wait_until="domcontentloaded")

    return {
        "url": page.url,
        "title": page.title(),
        "forms_found": page.locator("form").count(),
        "input_count": page.locator("input").count(),
        "button_count": page.locator("button").count(),
        "submission_performed": False,
    }
