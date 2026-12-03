
import json

from agent.nodes.memory_nodes import load_memory, save_memory
from database import db_manager


def test_memory_persistence_integration():
    """Verify memory can be saved and loaded from SQLite."""

    db_manager.init_db()

    test_key = "langgraph_integration_test"

    try:
        # Save test information.
        db_manager.set_memory(test_key, "Persistence successful")

        # Load memory through the LangGraph node.
        result = load_memory({})

        assert result["memory"][test_key] == "Persistence successful"

        # Save workflow information through the save node.
        state = {
            "memory": result["memory"],
            "memory_summary": "LangGraph memory integration successful",
            "run_id": 999,
            "run_status": "completed",
            "jobs_scraped": 10,
            "jobs_filtered": 5,
            "jobs_scored": 3,
            "applications_attempted": 0,
            "emails_sent": 0,
            "hr_drips_sent": 0,
        }

        save_result = save_memory(state)

        assert "last_run_information" in save_result["memory"]

        # Verify information persisted in SQLite.
        saved_summary = db_manager.get_memory("memory_summary")
        saved_run = db_manager.get_memory("last_run_information")

        assert saved_summary == state["memory_summary"]

        run_information = json.loads(saved_run)

        assert run_information["run_id"] == 999
        assert run_information["jobs_scraped"] == 10

    finally:
        # Remove test-specific data.
        db_manager.delete_memory(test_key)
        db_manager.delete_memory("memory_summary")
        db_manager.delete_memory("last_run_information")
