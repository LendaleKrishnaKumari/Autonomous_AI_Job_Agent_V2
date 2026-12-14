
from unittest.mock import MagicMock

from agent.nodes.scraper_nodes import scrape_jobs_node


def setup_mock_scrapers(
    monkeypatch,
    remoteok_jobs=None,
    arbeitnow_jobs=None,
    remotive_jobs=None,
    youth4work_jobs=None,
):
    remoteok = MagicMock()
    remoteok.scrape_jobs.return_value = (
        [] if remoteok_jobs is None else remoteok_jobs
    )

    arbeitnow = MagicMock()
    arbeitnow.scrape_jobs.return_value = (
        [] if arbeitnow_jobs is None else arbeitnow_jobs
    )

    remotive = MagicMock()
    remotive.scrape_jobs.return_value = (
        [] if remotive_jobs is None else remotive_jobs
    )

    monkeypatch.setattr(
        "agent.nodes.scraper_nodes.RemoteOKScraper",
        lambda: remoteok,
    )
    monkeypatch.setattr(
        "agent.nodes.scraper_nodes.ArbeitnowScraper",
        lambda: arbeitnow,
    )
    youth4work = MagicMock()
    youth4work.scrape_jobs.return_value = (
        [] if youth4work_jobs is None else youth4work_jobs
    )

    monkeypatch.setattr(
        "agent.nodes.scraper_nodes.RemotiveScraper",
        lambda: remotive,
    )
    monkeypatch.setattr(
        "agent.nodes.scraper_nodes.Youth4workScraper",
        lambda **kwargs: youth4work,
    )

    return remoteok, arbeitnow, remotive, youth4work


def test_scraper_node_success(monkeypatch):
    setup_mock_scrapers(
        monkeypatch,
        [{"title": "Python Developer", "job_url": "https://a.com/1"}],
        [{"title": "AI Engineer", "job_url": "https://b.com/1"}],
        [{"title": "ML Engineer", "job_url": "https://c.com/1"}],
        youth4work_jobs=[
            {"title": "Data Analyst", "job_url": "https://d.com/1"}
        ],
    )

    result = scrape_jobs_node({})

    assert result["jobs_scraped"] == 4
    assert len(result["raw_jobs"]) == 4
    assert result["warnings"] == []
    assert result["errors"] == []


def test_scraper_node_empty_results(monkeypatch):
    setup_mock_scrapers(monkeypatch)

    result = scrape_jobs_node({})

    assert result["raw_jobs"] == []
    assert result["jobs_scraped"] == 0
    assert len(result["warnings"]) == 4


def test_scraper_node_individual_portal_failure(monkeypatch):
    remoteok, _, _, _ = setup_mock_scrapers(
        monkeypatch,
        arbeitnow_jobs=[
            {"title": "Python Developer", "job_url": "https://a.com/1"}
        ],
        remotive_jobs=[
            {"title": "AI Engineer", "job_url": "https://b.com/1"}
        ],
    )

    remoteok.scrape_jobs.side_effect = Exception("API failure")

    result = scrape_jobs_node({})

    assert result["jobs_scraped"] == 2
    assert len(result["errors"]) == 1
    assert "RemoteOK scraping failed: API failure" in result["errors"][0]


def test_scraper_node_removes_duplicate_urls(monkeypatch):
    duplicate_url = "https://example.com/python-job"

    setup_mock_scrapers(
        monkeypatch,
        [{"title": "Python Developer", "job_url": duplicate_url}],
        [{"title": "Python Developer", "job_url": duplicate_url}],
        [{"title": "AI Engineer", "job_url": "https://example.com/ai-job"}],
    )

    result = scrape_jobs_node({})

    assert result["jobs_scraped"] == 2


def test_scraper_node_preserves_existing_warnings(monkeypatch):
    setup_mock_scrapers(
        monkeypatch,
        remoteok_jobs=[{"title": "Python Developer"}],
    )

    result = scrape_jobs_node({"warnings": ["Previous warning"]})

    assert "Previous warning" in result["warnings"]
    assert result["jobs_scraped"] == 1


def test_scraper_node_preserves_existing_errors(monkeypatch):
    setup_mock_scrapers(
        monkeypatch,
        arbeitnow_jobs=[{"title": "AI Engineer"}],
    )

    result = scrape_jobs_node({"errors": ["Previous error"]})

    assert result["errors"] == ["Previous error"]


def test_scraper_node_preserves_jobs_without_urls(monkeypatch):
    setup_mock_scrapers(
        monkeypatch,
        [{"title": "Python Developer"}],
        [{"title": "AI Engineer"}],
        [{"title": "ML Engineer"}],
        youth4work_jobs=[{"title": "Data Analyst"}],
    )

    result = scrape_jobs_node({})

    assert result["jobs_scraped"] == 4



def test_playwright_scraper_enabled_when_url_configured(monkeypatch):
    from agent.nodes import scraper_nodes

    setup_mock_scrapers(monkeypatch)

    selectors = {
        "listing": ".posting",
        "title": "h5[data-qa='posting-name']",
        "url": "a.posting-title",
    }

    monkeypatch.setattr(
        scraper_nodes, "HTML_JOB_LISTING_URL", ""
    )
    monkeypatch.setattr(
        scraper_nodes,
        "PLAYWRIGHT_JOB_LISTING_URL",
        "https://example.com/jobs",
    )
    monkeypatch.setattr(
        scraper_nodes, "PLAYWRIGHT_JOB_SELECTORS", selectors
    )

    playwright_scraper = MagicMock()
    playwright_scraper.scrape_jobs.return_value = [
        {
            "title": "AI Engineer",
            "job_url": "https://example.com/jobs/1",
        }
    ]

    constructor = MagicMock(return_value=playwright_scraper)

    monkeypatch.setattr(
        scraper_nodes,
        "PlaywrightJobScraper",
        constructor,
    )

    result = scrape_jobs_node({})

    constructor.assert_called_once_with(
        listing_url="https://example.com/jobs",
        source_name="PlaywrightHTML",
        selectors=selectors,
    )
    assert result["jobs_scraped"] == 1
    assert result["errors"] == []


def test_playwright_scraper_disabled_when_url_empty(monkeypatch):
    from agent.nodes import scraper_nodes

    setup_mock_scrapers(monkeypatch)

    monkeypatch.setattr(
        scraper_nodes, "HTML_JOB_LISTING_URL", ""
    )
    monkeypatch.setattr(
        scraper_nodes, "PLAYWRIGHT_JOB_LISTING_URL", ""
    )

    constructor = MagicMock()

    monkeypatch.setattr(
        scraper_nodes,
        "PlaywrightJobScraper",
        constructor,
    )

    result = scrape_jobs_node({})

    constructor.assert_not_called()
    assert result["jobs_scraped"] == 0
    assert len(result["warnings"]) == 4
    assert result["errors"] == []


def test_html_scraper_enabled_when_url_configured(monkeypatch):
    from agent.nodes import scraper_nodes

    setup_mock_scrapers(monkeypatch)

    selectors = {
        "listing": ".posting",
        "title": "h5[data-qa='posting-name']",
        "url": "a.posting-title",
    }

    monkeypatch.setattr(
        scraper_nodes,
        "HTML_JOB_LISTING_URL",
        "https://example.com/jobs",
    )
    monkeypatch.setattr(
        scraper_nodes,
        "HTML_JOB_SELECTORS",
        selectors,
    )
    monkeypatch.setattr(
        scraper_nodes,
        "PLAYWRIGHT_JOB_LISTING_URL",
        "",
    )

    html_scraper = MagicMock()
    html_scraper.scrape_jobs.return_value = [
        {
            "title": "Python Developer",
            "job_url": "https://example.com/jobs/1",
        }
    ]

    constructor = MagicMock(return_value=html_scraper)

    monkeypatch.setattr(
        scraper_nodes,
        "HTMLJobScraper",
        constructor,
    )

    result = scrape_jobs_node({})

    constructor.assert_called_once_with(
        listing_url="https://example.com/jobs",
        source_name="StaticHTML",
        selectors=selectors,
    )
    assert result["jobs_scraped"] == 1
    assert result["errors"] == []


def test_html_scraper_disabled_when_url_empty(monkeypatch):
    from agent.nodes import scraper_nodes

    setup_mock_scrapers(monkeypatch)

    monkeypatch.setattr(
        scraper_nodes, "HTML_JOB_LISTING_URL", ""
    )
    monkeypatch.setattr(
        scraper_nodes, "PLAYWRIGHT_JOB_LISTING_URL", ""
    )

    constructor = MagicMock()

    monkeypatch.setattr(
        scraper_nodes,
        "HTMLJobScraper",
        constructor,
    )

    result = scrape_jobs_node({})

    constructor.assert_not_called()
    assert result["jobs_scraped"] == 0
    assert len(result["warnings"]) == 4
    assert result["errors"] == []

def test_youth4work_failure_does_not_stop_other_scrapers(monkeypatch):
    remoteok, arbeitnow, remotive, youth4work = setup_mock_scrapers(
        monkeypatch,
        remoteok_jobs=[
            {"title": "Python Developer", "job_url": "https://a.com/1"}
        ],
        arbeitnow_jobs=[
            {"title": "AI Engineer", "job_url": "https://b.com/1"}
        ],
        remotive_jobs=[
            {"title": "ML Engineer", "job_url": "https://c.com/1"}
        ],
    )

    youth4work.scrape_jobs.side_effect = Exception("Youth4work unavailable")

    result = scrape_jobs_node({})

    assert result["jobs_scraped"] == 3
    assert len(result["errors"]) == 1
    assert "Youth4work scraping failed" in result["errors"][0]
    assert result["raw_jobs"][0]["title"] == "Python Developer"
