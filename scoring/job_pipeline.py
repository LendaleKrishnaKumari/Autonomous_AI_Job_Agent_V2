
"""
Job Processing Pipeline
Pre-filters, scores, ranks, and post-filters collected jobs.
"""

from scoring.job_ranker import rank_jobs
from scoring.job_filter import (
    pre_score_filter_jobs,
    filter_jobs,
)


def process_jobs(jobs):
    """
    Complete job processing workflow.

    Steps:
        1. Pre-filter incomplete, irrelevant, senior-title,
           and duplicate jobs.
        2. Score and rank the remaining jobs.
        3. Apply score and experience filters.

    Args:
        jobs (list): Raw normalized job dictionaries.

    Returns:
        list: Qualified jobs ranked by match score.
    """

    # Step 1: Pre-scoring filtering
    pre_filtered_jobs = pre_score_filter_jobs(jobs)

    # Step 2: Score and rank qualified jobs
    ranked_jobs = rank_jobs(pre_filtered_jobs)

    # Step 3: Post-scoring filtering
    qualified_jobs = filter_jobs(ranked_jobs)

    return qualified_jobs
