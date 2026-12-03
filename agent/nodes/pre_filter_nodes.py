
from scoring.job_filter import pre_score_filter_jobs


def pre_filter_jobs_node(state):
    """
    Filter raw jobs before sending them to the scoring engine.
    Removes incomplete, irrelevant, senior and duplicate jobs.
    """

    raw_jobs = state.get("raw_jobs", [])

    try:
        pre_filtered_jobs = pre_score_filter_jobs(raw_jobs)

        return {
            "pre_filtered_jobs": pre_filtered_jobs,
            "jobs_pre_filtered": len(pre_filtered_jobs),
            "warnings": state.get("warnings", []),
            "errors": state.get("errors", []),
        }

    except Exception as exc:
        return {
            "pre_filtered_jobs": [],
            "jobs_pre_filtered": 0,
            "warnings": state.get("warnings", []),
            "errors": state.get("errors", [])
            + [f"Pre-scoring filter failed: {str(exc)}"],
        }
