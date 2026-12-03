"""LangGraph nodes for loading user-specific candidate information."""

import logging

from candidate.user_profile_context import load_user_candidate_context

logger = logging.getLogger(__name__)


def load_profile_node(state: dict) -> dict:
    """
    Load the candidate profile belonging to the current workflow user.

    Legacy graph calls without a user_id remain compatible.
    Authenticated runs fail closed if their profile cannot be loaded.
    """

    user_id = state.get("user_id")

    if user_id is None:
        logger.info(
            "No user_id supplied; skipping personalized profile loading "
            "for legacy workflow compatibility."
        )
        return {"candidate_context": None}

    # Deliberately do not catch profile-loading errors here.
    # A personalized workflow must never continue using another profile.
    candidate_context = load_user_candidate_context(user_id)

    logger.info(
        "Loaded candidate context for user_id=%s",
        candidate_context["user_id"],
    )

    return {"candidate_context": candidate_context}
