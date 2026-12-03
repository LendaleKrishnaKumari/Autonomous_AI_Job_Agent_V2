
"""
Run intelligence-based job recommendations
and validate application readiness across database jobs.
"""

from collections import Counter

from database.db_manager import get_all_jobs
from intelligence.intelligence_engine import load_candidate_context
from intelligence.job_recommendation_engine import (
    rank_jobs_by_intelligence,
)


def main():

    print("\n========== INTELLIGENCE JOB RECOMMENDATIONS ==========\n")

    # 1. Retrieve database jobs
    database_jobs = get_all_jobs()
    jobs = [dict(job) for job in database_jobs]

    print(f"Total database jobs: {len(jobs)}")

    # 2. Load candidate context
    candidate_context = load_candidate_context()

    print(f"Candidate skills: {len(candidate_context['unified_skills'])}")
    print(f"Candidate projects: {len(candidate_context['projects'])}")

    # 3. Run intelligence-based ranking
    ranked_jobs = rank_jobs_by_intelligence(
        jobs,
        candidate_context,
    )

    print(f"\nSuccessfully analyzed: {len(ranked_jobs)}")
    print(f"Failed analyses: {len(jobs) - len(ranked_jobs)}")



        # Diagnostic: inspect eligible and uncertain jobs
    print("\n========== ELIGIBILITY DIAGNOSTICS ==========\n")

    for result in ranked_jobs:
        location = result.get("location_eligibility") or {}

        if location.get("status") == "Eligible":
            print(f"ELIGIBLE: {result['job'].get('title')}")
            print(f"Company: {result['job'].get('company')}")
            print(f"Fit Score: {result['job_fit']['overall_score']}")
            print(f"Reason: {location.get('reason')}")
            print("-" * 50)

    uncertain_reasons = Counter(
        (result.get("location_eligibility") or {}).get(
            "reason", "No reason provided"
        )
        for result in ranked_jobs
        if (result.get("location_eligibility") or {}).get("status")
        == "Uncertain"
    )

    print("\nUNCERTAIN ELIGIBILITY REASONS:")

    for reason, count in uncertain_reasons.most_common():
        print(f"{count}: {reason}")

    # 4. Calculate eligibility and decision distributions
    eligibility_counts = Counter()
    decision_counts = Counter()
    validation_issues = []

    for result in ranked_jobs:

        job = result["job"]
        fit = result["job_fit"]
        location = result.get("location_eligibility") or {}
        strategy = result.get("application_strategy") or {}

        eligibility_status = (
            location.get("status") or "Unknown"
        )

        decision = strategy.get("decision") or "Unknown"
        strategy_status = strategy.get("eligibility_status")

        eligibility_counts[eligibility_status] += 1
        decision_counts[decision] += 1

        title = job.get("title", "Unknown Job")

        # Verify strategy received the correct eligibility status
        if strategy_status != eligibility_status:
            validation_issues.append(
                f"{title}: Eligibility mismatch "
                f"(Analyzer={eligibility_status}, "
                f"Strategy={strategy_status})"
            )

        # An ineligible job must never be recommended for application
        if eligibility_status == "Ineligible" and decision != "Skip":
            validation_issues.append(
                f"{title}: Ineligible job has decision '{decision}'"
            )

        # Uncertain or unknown eligibility must require review
        if eligibility_status in ("Uncertain", "Unknown"):
            if decision != "Review":
                validation_issues.append(
                    f"{title}: {eligibility_status} job has "
                    f"decision '{decision}' instead of Review"
                )

        # Eligible jobs must follow the fit-score thresholds
        if eligibility_status == "Eligible":
            score = fit["overall_score"]

            expected_decision = (
                "Apply" if score >= 70
                else "Review" if score >= 55
                else "Skip"
            )

            if decision != expected_decision:
                validation_issues.append(
                    f"{title}: Expected {expected_decision}, "
                    f"received {decision}"
                )

    # 5. Display eligibility distribution
    print("\n========== LOCATION ELIGIBILITY DISTRIBUTION ==========\n")

    for status in ("Eligible", "Ineligible", "Uncertain", "Unknown"):
        print(f"{status}: {eligibility_counts.get(status, 0)}")

    print(
        f"\nTotal classified: {sum(eligibility_counts.values())}"
    )

    # 6. Display application decision distribution
    print("\n========== APPLICATION DECISION DISTRIBUTION ==========\n")

    for decision in ("Apply", "Review", "Skip", "Unknown"):
        print(f"{decision}: {decision_counts.get(decision, 0)}")

    print(
        f"\nTotal decisions: {sum(decision_counts.values())}"
    )

    # 7. Display validation results
    print("\n========== READINESS VALIDATION ==========\n")

    if validation_issues:
        print(f"Validation issues found: {len(validation_issues)}")

        for issue in validation_issues:
            print(f"[FAIL] {issue}")

    else:
        print("[PASS] Eligibility and strategy statuses match")
        print("[PASS] Ineligible jobs are marked Skip")
        print("[PASS] Uncertain/Unknown jobs are marked Review")
        print("[PASS] Eligible jobs follow fit-score thresholds")
        print("[PASS] All readiness validation checks passed")

    if len(ranked_jobs) != len(jobs):
        print("\n[WARNING] Not all database jobs were analyzed.")
    else:
        print("\n[PASS] Every database job was analyzed.")

    # 8. Display top 10 recommendations
    print("\n========== TOP 10 JOB RECOMMENDATIONS ==========\n")

    for index, result in enumerate(ranked_jobs[:10], start=1):

        job = result["job"]
        fit = result["job_fit"]
        strategy = result["application_strategy"]

        print(f"{index}. {job['title']}")
        print(f"   Company: {job.get('company')}")
        print(f"   Location: {job.get('location')}")
        print(f"   Intelligence Fit Score: {fit['overall_score']}/100")

        print("   Score Breakdown:")

        for component, score in fit["score_breakdown"].items():
            print(f"      {component}: {score}")

        print(f"   Fit Category: {fit['fit_category']}")
        print(f"   Evidence Status: {fit.get('evidence_status', 'Not Available')}")
        print(f"   Evidence Coverage: {fit.get('evidence_coverage', 0.0)}%")

        print("   Assessment Status:")
        print(f"      Experience: {fit['assessment_status']['experience']}")
        print(f"      Qualifications: {fit['assessment_status']['qualifications']}")
        print(f"   Eligibility: {strategy.get('eligibility_status')}")
        print(f"   Decision: {strategy['decision']}")
        print(f"   Priority: {strategy['priority']}")
        print("-" * 60)


if __name__ == "__main__":
    main()
