
"""
Intelligence-Based Job Recommendation Engine.

Analyzes jobs using the existing intelligence engine
and ranks them by candidate-specific job fit scores.
"""

from intelligence.intelligence_engine import analyze_single_job


def rank_jobs_by_intelligence(jobs, candidate_context):
    """
    Analyze and rank jobs based on candidate-specific fit scores.

    Args:
        jobs: List of job dictionaries.
        candidate_context: Candidate profile and skill context.

    Returns:
        List of intelligence analysis results ranked by fit score.
    """

    analyzed_jobs = []

    for job in jobs:
        analysis = analyze_single_job(job, candidate_context)
        analyzed_jobs.append(analysis)

    ranked_jobs = sorted(
        analyzed_jobs,
        key=lambda result: result["job_fit"]["overall_score"],
        reverse=True
    )

    return ranked_jobs
