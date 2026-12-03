
import logging

from scoring.job_filter import filter_jobs
from intelligence.intelligence_engine import (
    analyze_single_job,
    load_candidate_context,
)
from candidate.user_profile_context import load_user_candidate_context

logger = logging.getLogger(__name__)


def filter_jobs_node(state: dict) -> dict:
    """
    Apply rule-based filters followed by intelligence-based
    eligibility analysis.

    Eligible jobs proceed to application preparation.
    Uncertain jobs are separated for manual review.
    Ineligible jobs are tracked separately.
    """
    warnings = list(state.get("warnings", []))
    errors = list(state.get("errors", []))

    try:
        scored_jobs = state.get("scored_jobs", [])
        user_id = state.get("user_id")

        if user_id is not None:
            candidate_context = state.get("candidate_context")
            if not candidate_context:
                raise RuntimeError(
                    "Authenticated filtering requires candidate_context. "
                    "Refusing to use the shared candidate profile."
                )
            shortlisted_jobs = filter_jobs(
                scored_jobs,
                candidate_context=candidate_context,
            )
        else:
            candidate_context = None
            shortlisted_jobs = filter_jobs(scored_jobs)

        eligible_jobs = []
        manual_review_jobs = []
        ineligible_jobs = []
        analyzed_count = 0

        if shortlisted_jobs:
            if user_id is None:
                candidate_context = load_candidate_context()

            for original_job in shortlisted_jobs:
                job = dict(original_job)

                try:
                    analysis = analyze_single_job(
                        job,
                        candidate_context,
                    )

                    analyzed_count += 1

                    eligibility = analysis.get(
                        "location_eligibility", {}
                    ).get("status", "Uncertain")

                    job["intelligence"] = analysis
                    job["job_analysis"] = analysis.get(
                        "job_analysis", {}
                    )
                    job["skill_gap"] = analysis.get(
                        "skill_gap", {}
                    )
                    job["job_fit"] = analysis.get(
                        "job_fit", {}
                    )
                    job["location_eligibility"] = analysis.get(
                        "location_eligibility", {}
                    )
                    job["application_strategy"] = analysis.get(
                        "application_strategy", {}
                    )
                    job["preparation_plan"] = analysis.get(
                        "preparation_plan", {}
                    )

                    job["eligibility_status"] = eligibility

                    if eligibility == "Eligible":
                        eligible_jobs.append(job)

                    elif eligibility == "Uncertain":
                        job["requires_manual_review"] = True
                        manual_review_jobs.append(job)

                    elif eligibility == "Ineligible":
                        ineligible_jobs.append(job)

                        logger.info(
                            "Excluded ineligible job: %s",
                            job.get("title", "Unknown"),
                        )

                    else:
                        job["eligibility_status"] = "Uncertain"
                        job["requires_manual_review"] = True
                        manual_review_jobs.append(job)

                except Exception as analysis_error:
                    logger.exception(
                        "Intelligence analysis failed for job: %s",
                        job.get("title", "Unknown"),
                    )

                    job["eligibility_status"] = "Uncertain"
                    job["requires_manual_review"] = True
                    job["intelligence_error"] = str(analysis_error)
                    manual_review_jobs.append(job)

                    warnings.append(
                        "Intelligence analysis failed for "
                        f"{job.get('title', 'Unknown')}; "
                        "job moved to manual review."
                    )

        # Rank confirmed eligible jobs by intelligence fit score.
        eligible_jobs.sort(
            key=lambda job: job.get("job_fit", {}).get(
                "overall_score", 0
            ),
            reverse=True,
        )

        if scored_jobs and not shortlisted_jobs:
            warnings.append(
                "No jobs passed the configured filters."
            )

        if manual_review_jobs:
            warnings.append(
                f"{len(manual_review_jobs)} jobs require manual "
                "eligibility review."
            )

        logger.info(
            "Filtering and intelligence analysis completed: "
            "%d eligible, %d manual review, %d ineligible, "
            "%d analyzed",
            len(eligible_jobs),
            len(manual_review_jobs),
            len(ineligible_jobs),
            analyzed_count,
        )

        return {
            "filtered_jobs": eligible_jobs,
            "eligible_jobs": eligible_jobs,
            "manual_review_jobs": manual_review_jobs,
            "ineligible_jobs": ineligible_jobs,
            "intelligence_analyzed": analyzed_count,
            "jobs_filtered": len(eligible_jobs),
            "jobs_analyzed": len(shortlisted_jobs),
            "warnings": warnings,
            "errors": errors,
        }

    except Exception as error:
        logger.exception("Filtering node failed")
        errors.append(f"Filtering failed: {error}")

        return {
            "filtered_jobs": [],
            "eligible_jobs": [],
            "manual_review_jobs": [],
            "ineligible_jobs": [],
            "intelligence_analyzed": 0,
            "jobs_filtered": 0,
            "jobs_analyzed": 0,
            "warnings": warnings,
            "errors": errors,
        }
