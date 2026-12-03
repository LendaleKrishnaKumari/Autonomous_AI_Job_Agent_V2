"""
Job Ranking Engine
Scores multiple jobs and ranks them by relevance.
"""

from scoring.job_scorer import calculate_job_score


def rank_jobs(jobs, candidate_context=None):
    """
    Score and rank jobs from highest to lowest match.

    Args:
        jobs (list): List of normalized job dictionaries.

    Returns:
        list: Ranked jobs with match scores and scoring details.
    """

    ranked_jobs = []

    for job in jobs:
        # Extract job information
        title = job.get("title", "")
        description = job.get("description", "")
        location = job.get("location", "")

        # Calculate job match score
        if candidate_context is None:
            scoring_result = calculate_job_score(
                title,
                description,
                location
            )
        else:
            scoring_result = calculate_job_score(
                title,
                description,
                location,
                candidate_context=candidate_context
            )

        # Preserve original job data and add scoring information
        ranked_job = job.copy()

        ranked_job["match_score"] = scoring_result["total_score"]
        ranked_job["match_details"] = scoring_result["breakdown"]

        ranked_jobs.append(ranked_job)

    # Sort jobs by match score (highest first)
    ranked_jobs.sort(
        key=lambda job: job["match_score"],
        reverse=True
    )

    return ranked_jobs
