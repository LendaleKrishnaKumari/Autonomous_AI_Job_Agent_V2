
from unittest.mock import patch

from agent.nodes.filter_nodes import filter_jobs_node


def mock_intelligence_analysis(status="Eligible", score=80):
    return {
        "job": {"title": "Python Developer"},
        "job_analysis": {"skills": {}},
        "skill_gap": {"missing_skills": []},
        "job_fit": {"overall_score": score},
        "location_eligibility": {
            "status": status,
            "reason": "Test eligibility result",
        },
        "application_strategy": {"priority": "high"},
        "preparation_plan": {},
    }


def test_filter_node_success():
    scored_jobs = [
        {"title": "Python Developer", "match_score": 85},
        {"title": "AI Engineer", "match_score": 90},
    ]
    filtered_jobs = [scored_jobs[0]]

    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=filtered_jobs,
    ) as mock_filter, patch(
        "agent.nodes.filter_nodes.load_candidate_context",
        return_value={},
    ), patch(
        "agent.nodes.filter_nodes.analyze_single_job",
        return_value=mock_intelligence_analysis("Eligible"),
    ):

        result = filter_jobs_node({"scored_jobs": scored_jobs})

    mock_filter.assert_called_once_with(scored_jobs)

    assert len(result["filtered_jobs"]) == 1
    assert result["filtered_jobs"][0]["eligibility_status"] == "Eligible"
    assert result["jobs_filtered"] == 1
    assert result["intelligence_analyzed"] == 1


def test_filter_node_empty_jobs():
    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=[],
    ):
        result = filter_jobs_node({"scored_jobs": []})

    assert result["filtered_jobs"] == []
    assert result["manual_review_jobs"] == []
    assert result["jobs_filtered"] == 0


def test_filter_node_no_eligible_jobs():
    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=[],
    ):
        result = filter_jobs_node({
            "scored_jobs": [
                {"title": "Senior Developer", "match_score": 90}
            ]
        })

    assert any(
        "No jobs passed" in warning
        for warning in result["warnings"]
    )


def test_filter_node_exception():
    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        side_effect=Exception("Filter error"),
    ):
        result = filter_jobs_node({
            "scored_jobs": [{"title": "Python Developer"}],
            "errors": ["Previous error"],
        })

    assert result["filtered_jobs"] == []
    assert len(result["errors"]) == 2
    assert "Filtering failed: Filter error" in result["errors"][1]


def test_uncertain_jobs_are_moved_to_manual_review():
    job = {"title": "Python Developer", "match_score": 85}

    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=[job],
    ), patch(
        "agent.nodes.filter_nodes.load_candidate_context",
        return_value={},
    ), patch(
        "agent.nodes.filter_nodes.analyze_single_job",
        return_value=mock_intelligence_analysis("Uncertain"),
    ):

        result = filter_jobs_node({"scored_jobs": [job]})

    assert result["filtered_jobs"] == []
    assert len(result["manual_review_jobs"]) == 1
    assert result["manual_review_jobs"][0]["requires_manual_review"] is True


def test_ineligible_jobs_are_excluded():
    job = {"title": "Python Developer", "match_score": 85}

    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=[job],
    ), patch(
        "agent.nodes.filter_nodes.load_candidate_context",
        return_value={},
    ), patch(
        "agent.nodes.filter_nodes.analyze_single_job",
        return_value=mock_intelligence_analysis("Ineligible"),
    ):

        result = filter_jobs_node({"scored_jobs": [job]})

    assert result["filtered_jobs"] == []
    assert result["manual_review_jobs"] == []
    assert result["jobs_filtered"] == 0


def test_intelligence_analysis_failure_moves_job_to_manual_review():
    job = {"title": "Python Developer", "match_score": 85}

    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=[job],
    ), patch(
        "agent.nodes.filter_nodes.load_candidate_context",
        return_value={},
    ), patch(
        "agent.nodes.filter_nodes.analyze_single_job",
        side_effect=Exception("Analysis error"),
    ):

        result = filter_jobs_node({"scored_jobs": [job]})

    assert result["filtered_jobs"] == []
    assert len(result["manual_review_jobs"]) == 1
    assert result["manual_review_jobs"][0]["eligibility_status"] == "Uncertain"
    assert result["manual_review_jobs"][0]["requires_manual_review"] is True
def test_authenticated_filtering_uses_user_candidate_context():
    """Authenticated filtering must use the context from AgentState."""

    job = {"title": "Python Developer", "match_score": 85}
    user_context = {
        "user_id": 1,
        "profile": {"headline": "User-specific profile"},
        "unified_skills": ["Python", "SQL"],
    }

    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=[job],
    ), patch(
        "agent.nodes.filter_nodes.load_candidate_context",
        side_effect=AssertionError("Shared profile must not be loaded"),
    ) as shared_loader, patch(
        "agent.nodes.filter_nodes.analyze_single_job",
        return_value=mock_intelligence_analysis("Eligible"),
    ) as analyze:

        result = filter_jobs_node({
            "user_id": 1,
            "candidate_context": user_context,
            "scored_jobs": [job],
        })

    shared_loader.assert_not_called()
    analyze.assert_called_once()
    assert analyze.call_args.args[1] is user_context
    assert len(result["eligible_jobs"]) == 1
    assert result["errors"] == []


def test_authenticated_filtering_rejects_missing_candidate_context():
    """Authenticated filtering must never fall back to the shared profile."""

    job = {"title": "Python Developer", "match_score": 85}

    with patch(
        "agent.nodes.filter_nodes.filter_jobs",
        return_value=[job],
    ), patch(
        "agent.nodes.filter_nodes.load_candidate_context",
    ) as shared_loader, patch(
        "agent.nodes.filter_nodes.analyze_single_job",
    ) as analyze:

        result = filter_jobs_node({
            "user_id": 1,
            "candidate_context": None,
            "scored_jobs": [job],
        })

    shared_loader.assert_not_called()
    analyze.assert_not_called()
    assert result["eligible_jobs"] == []
    assert any(
        "Authenticated filtering requires candidate_context" in error
        for error in result["errors"]
    )
