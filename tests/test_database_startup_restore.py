
import pytest

import dashboard.app as dashboard_app


def test_startup_restore_disabled_by_default(monkeypatch):
    monkeypatch.delenv("RESTORE_DATABASE_FROM_SUPABASE", raising=False)

    def unexpected_restore(**kwargs):
        pytest.fail("Database restore should not run by default.")

    monkeypatch.setattr(
        dashboard_app,
        "restore_database_from_supabase",
        unexpected_restore,
    )

    assert dashboard_app.restore_database_on_startup() is False


def test_startup_restore_disabled_when_false(monkeypatch):
    monkeypatch.setenv("RESTORE_DATABASE_FROM_SUPABASE", "false")

    def unexpected_restore(**kwargs):
        pytest.fail("Database restore should not run when disabled.")

    monkeypatch.setattr(
        dashboard_app,
        "restore_database_from_supabase",
        unexpected_restore,
    )

    assert dashboard_app.restore_database_on_startup() is False


def test_startup_restore_runs_when_enabled(monkeypatch):
    monkeypatch.setenv("RESTORE_DATABASE_FROM_SUPABASE", "true")

    calls = []

    def mock_restore(database_path):
        calls.append(database_path)

    monkeypatch.setattr(
        dashboard_app,
        "restore_database_from_supabase",
        mock_restore,
    )

    result = dashboard_app.restore_database_on_startup()

    assert result is True
    assert calls == [dashboard_app.settings.DATABASE_PATH]


def test_startup_restore_rejects_invalid_setting(monkeypatch):
    monkeypatch.setenv("RESTORE_DATABASE_FROM_SUPABASE", "yes")

    with pytest.raises(RuntimeError):
        dashboard_app.restore_database_on_startup()


def test_startup_restore_propagates_restore_failure(monkeypatch):
    monkeypatch.setenv("RESTORE_DATABASE_FROM_SUPABASE", "true")

    def failing_restore(database_path):
        raise RuntimeError("Simulated restore failure")

    monkeypatch.setattr(
        dashboard_app,
        "restore_database_from_supabase",
        failing_restore,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated restore failure",
    ):
        dashboard_app.restore_database_on_startup()
