
"""
Memory nodes for the LangGraph job application workflow.

These nodes reuse the existing SQLite database manager.
"""

import logging

from database import db_manager

logger = logging.getLogger(__name__)


def load_memory(state: dict) -> dict:
    """
    Load persistent agent memory from SQLite.

    Returns:
        A dictionary containing the loaded memory and summary.
    """

    try:
        # Initialize the existing database.
        db_manager.init_db()

        # Memory is private to the workflow owner after migration.
        user_id = state.get("user_id")
        db_manager.require_user_scope("agent_memory", user_id)
        owner_kwargs = {"user_id": user_id} if user_id is not None else {}
        memory_rows = db_manager.get_all_memory(**owner_kwargs)

        memory = {
            row["memory_key"]: row["memory_value"]
            for row in memory_rows
        }

        logger.info(
            "Loaded %d persistent memory entries",
            len(memory),
        )

        return {
            "memory": memory,
            "memory_summary": memory.get(
                "memory_summary",
                state.get("memory_summary", ""),
            ),
        }

    except Exception as error:
        logger.exception("Failed to load agent memory")

        existing_errors = state.get("errors", [])

        return {
            "memory": {},
            "memory_summary": "",
            "errors": existing_errors
            + [f"Memory loading failed: {error}"],
        }



def save_memory(state: dict) -> dict:
    """
    Save important workflow information to persistent SQLite memory.
    """

    try:
        memory = state.get("memory", {})
        user_id = state.get("user_id")
        db_manager.require_user_scope("agent_memory", user_id)
        owner_kwargs = {"user_id": user_id} if user_id is not None else {}

        # Save the latest workflow summary.
        summary = state.get("memory_summary", "")

        if summary:
            db_manager.set_memory("memory_summary", summary, **owner_kwargs)

        # Save the latest run information.
        run_information = {
            "run_id": state.get("run_id"),
            "run_status": state.get("run_status"),
            "jobs_scraped": state.get("jobs_scraped", 0),
            "jobs_filtered": state.get("jobs_filtered", 0),
            "jobs_scored": state.get("jobs_scored", 0),
            "applications_attempted": state.get(
                "applications_attempted", 0
            ),
            "emails_sent": state.get("emails_sent", 0),
            "hr_drips_sent": state.get("hr_drips_sent", 0),
        }

        import json

        db_manager.set_memory(
            "last_run_information",
            json.dumps(run_information),
            **owner_kwargs,
        )

        logger.info("Agent memory saved successfully")

        return {
            "memory": {
                **memory,
                "last_run_information": json.dumps(run_information),
            }
        }

    except Exception as error:
        logger.exception("Failed to save agent memory")

        return {
            "errors": state.get("errors", [])
            + [f"Memory saving failed: {error}"],
        }
