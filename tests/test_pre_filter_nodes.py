
from agent.nodes.pre_filter_nodes import pre_filter_jobs_node


def create_job(title, company="Test Company", description="Python developer role", url=""):
    return {
        "title": title,
        "company": company,
        "description": description,
        "location": "India",
        "url": url,
    }


def test_pre_filter_node_keeps_valid_jobs():
    state = {
        "raw_jobs": [
            create_job(
                "Python Developer",
                url="https://example.com/1",
            ),
            create_job(
                "AI Engineer",
                url="https://example.com/2",
            ),
        ]
    }

    result = pre_filter_jobs_node(state)

    assert len(result["pre_filtered_jobs"]) == 2
    assert result["jobs_pre_filtered"] == 2


def test_pre_filter_node_removes_senior_jobs():
    state = {
        "raw_jobs": [
            create_job("Senior AI Engineer"),
            create_job("Python Developer"),
        ]
    }

    result = pre_filter_jobs_node(state)

    assert len(result["pre_filtered_jobs"]) == 1
    assert result["pre_filtered_jobs"][0]["title"] == "Python Developer"


def test_pre_filter_node_removes_irrelevant_jobs():
    state = {
        "raw_jobs": [
            create_job("Accountant"),
            create_job("Data Scientist"),
        ]
    }

    result = pre_filter_jobs_node(state)

    assert len(result["pre_filtered_jobs"]) == 1
    assert result["pre_filtered_jobs"][0]["title"] == "Data Scientist"


def test_pre_filter_node_removes_missing_descriptions():
    state = {
        "raw_jobs": [
            create_job("Python Developer", description=""),
            create_job("AI Engineer"),
        ]
    }

    result = pre_filter_jobs_node(state)

    assert len(result["pre_filtered_jobs"]) == 1
    assert result["jobs_pre_filtered"] == 1


def test_pre_filter_node_removes_duplicates():
    job = create_job(
        "Python Developer",
        url="https://example.com/1",
    )

    state = {"raw_jobs": [job, job.copy()]}

    result = pre_filter_jobs_node(state)

    assert len(result["pre_filtered_jobs"]) == 1


def test_pre_filter_node_handles_empty_input():
    result = pre_filter_jobs_node({"raw_jobs": []})

    assert result["pre_filtered_jobs"] == []
    assert result["jobs_pre_filtered"] == 0


def test_pre_filter_node_preserves_existing_warnings_and_errors():
    state = {
        "raw_jobs": [],
        "warnings": ["Existing warning"],
        "errors": ["Existing error"],
    }

    result = pre_filter_jobs_node(state)

    assert result["warnings"] == ["Existing warning"]
    assert result["errors"] == ["Existing error"]


def test_pre_filter_node_handles_filter_exception(monkeypatch):
    def failing_filter(jobs):
        raise RuntimeError("Test filter failure")

    monkeypatch.setattr(
        "agent.nodes.pre_filter_nodes.pre_score_filter_jobs",
        failing_filter,
    )

    state = {
        "raw_jobs": [create_job("Python Developer")],
        "warnings": [],
        "errors": [],
    }

    result = pre_filter_jobs_node(state)

    assert result["pre_filtered_jobs"] == []
    assert result["jobs_pre_filtered"] == 0
    assert any(
        "Pre-scoring filter failed" in error
        for error in result["errors"]
    )
