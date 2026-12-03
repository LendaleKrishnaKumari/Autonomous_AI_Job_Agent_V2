
from unittest.mock import patch

from agent.nodes.scoring_nodes import score_jobs_node


import pytest

from config import settings


@pytest.fixture(autouse=True)
def disable_gemini_for_scoring_node_tests(monkeypatch):
    """Prevent unit tests from making real Gemini API calls."""
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")


def test_scoring_node_success():
    raw_jobs = [
        {"title": "Python Developer"},
        {"title": "AI Engineer"},
    ]

    scored_jobs = [
        {"title": "AI Engineer", "match_score": 90},
        {"title": "Python Developer", "match_score": 80},
    ]

    with patch(
        "agent.nodes.scoring_nodes.rank_jobs",
        return_value=scored_jobs,
    ) as mock_rank:
        result = score_jobs_node({"raw_jobs": raw_jobs})

    mock_rank.assert_called_once_with(raw_jobs)
    assert result["scored_jobs"] == scored_jobs
    assert result["jobs_scored"] == 2
    assert result["warnings"] == []


def test_scoring_node_empty_jobs():
    with patch(
        "agent.nodes.scoring_nodes.rank_jobs",
        return_value=[],
    ):
        result = score_jobs_node({"raw_jobs": []})

    assert result["scored_jobs"] == []
    assert result["jobs_scored"] == 0
    assert result["warnings"] == []


def test_scoring_node_no_scored_jobs():
    with patch(
        "agent.nodes.scoring_nodes.rank_jobs",
        return_value=[],
    ):
        result = score_jobs_node({
            "raw_jobs": [{"title": "Python Developer"}]
        })

    assert result["scored_jobs"] == []
    assert result["jobs_scored"] == 0
    assert any(
        "No jobs were successfully scored" in warning
        for warning in result["warnings"]
    )


def test_scoring_node_exception():
    with patch(
        "agent.nodes.scoring_nodes.rank_jobs",
        side_effect=Exception("Scoring error"),
    ):
        result = score_jobs_node({
            "raw_jobs": [{"title": "Python Developer"}],
            "errors": ["Previous error"],
        })

    assert result["scored_jobs"] == []
    assert result["jobs_scored"] == 0
    assert len(result["errors"]) == 2
    assert "Scoring failed: Scoring error" in result["errors"][1]


def test_scoring_node_preserves_existing_warnings():
    with patch(
        "agent.nodes.scoring_nodes.rank_jobs",
        return_value=[{"title": "Python Developer", "match_score": 80}],
    ):
        result = score_jobs_node({
            "raw_jobs": [{"title": "Python Developer"}],
            "warnings": ["Previous warning"],
        })

    assert result["warnings"] == ["Previous warning"]
    assert result["jobs_scored"] == 1



def test_persist_scored_job_updates_existing_record():
    from agent.nodes.scoring_nodes import persist_scored_jobs

    scored_jobs = [{
        "job_hash": "test-hash-123",
        "title": "Python Developer",
        "match_score": 85,
        "scoring_method": "gemini",
        "match_details": {
            "skills": 9,
            "role": 8,
            "matched_skills": ["Python"],
            "missing_skills": ["Docker"],
            "explanation": "Good match",
        },
    }]

    with (
        patch("agent.nodes.scoring_nodes.db_manager.init_db"),
        patch(
            "agent.nodes.scoring_nodes.db_manager.get_job_by_hash",
            return_value={"id": 101},
        ),
        patch(
            "agent.nodes.scoring_nodes.db_manager.update_job_score"
        ) as mock_update,
    ):
        persisted, failed = persist_scored_jobs(scored_jobs)

    assert persisted == 1
    assert failed == 0

    mock_update.assert_called_once()
    kwargs = mock_update.call_args.kwargs

    assert kwargs["job_id"] == 101
    assert kwargs["relevance_score"] == 85
    assert kwargs["score_breakdown"]["scoring_method"] == "gemini"


def test_persist_scored_job_inserts_new_record():
    from agent.nodes.scoring_nodes import persist_scored_jobs

    scored_jobs = [{
        "job_hash": "new-job-hash",
        "title": "AI Engineer",
        "match_score": 90,
        "match_details": {"skills": 9},
    }]

    with (
        patch("agent.nodes.scoring_nodes.db_manager.init_db"),
        patch(
            "agent.nodes.scoring_nodes.db_manager.get_job_by_hash",
            return_value=None,
        ),
        patch(
            "agent.nodes.scoring_nodes.db_manager.insert_job",
            return_value=202,
        ) as mock_insert,
        patch(
            "agent.nodes.scoring_nodes.db_manager.update_job_score"
        ) as mock_update,
    ):
        persisted, failed = persist_scored_jobs(scored_jobs)

    assert persisted == 1
    assert failed == 0
    mock_insert.assert_called_once_with(scored_jobs[0])
    assert mock_update.call_args.kwargs["job_id"] == 202


def test_persist_scored_job_handles_database_failure():
    from agent.nodes.scoring_nodes import persist_scored_jobs

    scored_jobs = [{
        "job_hash": "failure-hash",
        "title": "ML Engineer",
        "match_score": 80,
        "match_details": {},
    }]

    with (
        patch("agent.nodes.scoring_nodes.db_manager.init_db"),
        patch(
            "agent.nodes.scoring_nodes.db_manager.get_job_by_hash",
            side_effect=Exception("Database unavailable"),
        ),
    ):
        persisted, failed = persist_scored_jobs(scored_jobs)

    assert persisted == 0
    assert failed == 1


def test_persist_scored_jobs_skips_jobs_without_hash():
    from agent.nodes.scoring_nodes import persist_scored_jobs

    scored_jobs = [{
        "title": "Python Developer",
        "match_score": 80,
    }]

    with patch(
        "agent.nodes.scoring_nodes.db_manager.init_db"
    ) as mock_init:
        persisted, failed = persist_scored_jobs(scored_jobs)

    assert persisted == 0
    assert failed == 0
    mock_init.assert_not_called()

def test_authenticated_scoring_forwards_user_context():
    candidate_context = {
        "user_id": 1,
        "unified_skills": ["Python", "Machine Learning"],
        "preferences": {
            "roles": ["AI Engineer"],
            "locations": ["India"],
        },
    }

    scored_jobs = [{
        "job_hash": "authenticated-test-job",
        "title": "AI Engineer",
        "match_score": 90,
        "match_details": {},
    }]

    with (
        patch(
            "agent.nodes.scoring_nodes.score_jobs_with_llm",
            return_value=scored_jobs,
        ) as mock_scorer,
        patch(
            "agent.nodes.scoring_nodes.persist_scored_jobs",
            return_value=(1, 0),
        ) as mock_persist,
    ):
        result = score_jobs_node({
            "user_id": 1,
            "candidate_context": candidate_context,
            "raw_jobs": [{"title": "AI Engineer"}],
        })

    mock_scorer.assert_called_once_with(
        [{"title": "AI Engineer"}],
        fallback_ranker=__import__(
            "agent.nodes.scoring_nodes",
            fromlist=["rank_jobs"],
        ).rank_jobs,
        candidate_context=candidate_context,
    )

    mock_persist.assert_called_once_with(
        scored_jobs,
        user_id=1,
    )

    assert result["jobs_scored"] == 1
    assert result["scored_jobs"] == scored_jobs


def test_authenticated_scoring_rejects_missing_candidate_context():
    with (
        patch(
            "agent.nodes.scoring_nodes.score_jobs_with_llm"
        ) as mock_scorer,
        patch(
            "agent.nodes.scoring_nodes.persist_scored_jobs"
        ) as mock_persist,
    ):
        result = score_jobs_node({
            "user_id": 1,
            "raw_jobs": [{"title": "AI Engineer"}],
        })

    mock_scorer.assert_not_called()
    mock_persist.assert_not_called()

    assert result["scored_jobs"] == []
    assert result["jobs_scored"] == 0
    assert any(
        "candidate_context" in error
        for error in result["errors"]
    )
