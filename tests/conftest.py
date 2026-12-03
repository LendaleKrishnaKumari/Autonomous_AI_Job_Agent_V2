
import pytest
from config import settings


@pytest.fixture(autouse=True)
def disable_live_gemini_for_all_tests(monkeypatch):
    """Prevent automated tests from making real Gemini API calls."""
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")


@pytest.fixture(autouse=True)
def isolate_database_for_all_tests(tmp_path, monkeypatch):
    """
    Give every test an isolated temporary SQLite database.

    Prevent tests from reading or modifying the real project database.
    Tests requiring a migrated multi-user schema can configure and
    migrate their own database explicitly.
    """
    from database import db_manager

    test_database = tmp_path / "job_agent_test.db"

    monkeypatch.setattr(
        db_manager,
        "DATABASE_PATH",
        test_database,
    )

    db_manager.init_db()

    yield
