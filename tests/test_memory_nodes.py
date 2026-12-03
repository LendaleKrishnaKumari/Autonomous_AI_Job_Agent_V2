
from agent.nodes.memory_nodes import load_memory
from agent.nodes.memory_nodes import save_memory



def test_load_memory_returns_saved_entries(monkeypatch):
    """Verify saved database entries are loaded."""

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.init_db",
        lambda: None,
    )

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.get_all_memory",
        lambda: [
            {
                "memory_key": "last_run",
                "memory_value": "2026-11-25",
            },
            {
                "memory_key": "memory_summary",
                "memory_value": "Previous run completed",
            },
        ],
    )

    result = load_memory({})

    assert result["memory"]["last_run"] == "2026-11-25"
    assert result["memory_summary"] == "Previous run completed"


def test_load_memory_handles_empty_database(monkeypatch):
    """Verify empty memory is handled correctly."""

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.init_db",
        lambda: None,
    )

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.get_all_memory",
        lambda: [],
    )

    result = load_memory({})

    assert result["memory"] == {}
    assert result["memory_summary"] == ""


def test_load_memory_handles_database_error(monkeypatch):
    """Verify database failures do not crash the node."""

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.init_db",
        lambda: None,
    )

    def raise_error():
        raise RuntimeError("Database connection failed")

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.get_all_memory",
        raise_error,
    )

    result = load_memory({"errors": [], "warnings": []})

    assert result["memory"] == {}
    assert len(result["errors"]) == 1
    assert "Database connection failed" in result["errors"][0]



def test_save_memory_stores_run_information(monkeypatch):
    """Verify run information is saved."""

    saved_values = {}

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.set_memory",
        lambda key, value: saved_values.update({key: value}),
    )

    state = {
        "memory": {},
        "memory_summary": "Test run completed",
        "run_id": 10,
        "run_status": "completed",
        "jobs_scraped": 100,
        "jobs_filtered": 50,
        "jobs_scored": 40,
        "applications_attempted": 5,
        "emails_sent": 2,
        "hr_drips_sent": 1,
    }

    result = save_memory(state)

    assert saved_values["memory_summary"] == "Test run completed"
    assert "last_run_information" in saved_values
    assert result["memory"]["last_run_information"]


def test_save_memory_handles_database_error(monkeypatch):
    """Verify database failures are recorded."""

    def raise_error(key, value):
        raise RuntimeError("Database write failed")

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.set_memory",
        raise_error,
    )

    result = save_memory({
        "memory": {},
        "errors": [],
    })

    assert len(result["errors"]) == 1
    assert "Database write failed" in result["errors"][0]
