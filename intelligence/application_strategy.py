"""
Application Strategy Engine

Determines whether a job should be pursued and its application priority
based on the Job Fit Analysis score.
"""

# Job application decision thresholds
APPLY_THRESHOLD = 70
REVIEW_THRESHOLD = 55

# Application priorities
PRIORITY_VERY_HIGH = "Very High"
PRIORITY_HIGH = "High"
PRIORITY_MEDIUM = "Medium"
PRIORITY_LOW = "Low"

# Application decisions
DECISION_APPLY = "Apply"
DECISION_REVIEW = "Review"
DECISION_SKIP = "Skip"


def determine_application_decision(fit_score):
    """Determine whether to apply, review, or skip a job."""

    if fit_score >= APPLY_THRESHOLD:
        return DECISION_APPLY

    elif fit_score >= REVIEW_THRESHOLD:
        return DECISION_REVIEW

    else:
        return DECISION_SKIP


def determine_application_priority(fit_score):
    """Determine application priority based on job fit score."""

    if fit_score >= 85:
        return PRIORITY_VERY_HIGH

    elif fit_score >= 70:
        return PRIORITY_HIGH

    elif fit_score >= 55:
        return PRIORITY_MEDIUM

    else:
        return PRIORITY_LOW



def generate_recommended_actions(fit_score):
    """Generate recommended actions based on job fit score."""

    if fit_score >= 85:
        return [
            "Apply immediately",
            "Tailor resume to the job description",
            "Prepare for technical interview",
        ]

    elif fit_score >= 70:
        return [
            "Tailor resume to the job description",
            "Highlight relevant projects",
            "Review required skills before applying",
        ]

    elif fit_score >= 55:
        return [
            "Analyze missing skills",
            "Improve resume alignment",
            "Review the job requirements before deciding",
        ]

    else:
        return [
            "Identify major skill gaps",
            "Consider skipping this application",
            "Focus on better-matching opportunities",
        ]



def generate_strategy_reason(fit_score):
    """Generate an explanation for the application strategy."""

    if fit_score >= 85:
        return (
            "Excellent job match. Your skills and qualifications strongly "
            "align with this role. Applying is highly recommended."
        )

    elif fit_score >= 70:
        return (
            "Good job match. You meet many of the role requirements. "
            "Tailoring your resume before applying can improve your chances."
        )

    elif fit_score >= 55:
        return (
            "Moderate job match. Some requirements align with your profile, "
            "but reviewing skill gaps before applying is recommended."
        )

    else:
        return (
            "Low job match. Significant skill gaps may exist. "
            "Consider prioritizing more suitable opportunities."
        )



def determine_readiness_decision(fit_score, eligibility_status):
    """
    Determine application readiness using both job fit
    and location/work authorization eligibility.
    """

    if eligibility_status == "Ineligible":
        return DECISION_SKIP

    if eligibility_status in ("Uncertain", "Unknown"):
        return DECISION_REVIEW

    if eligibility_status == "Eligible":
        return determine_application_decision(fit_score)

    return DECISION_REVIEW




def generate_application_strategy(
    fit_score,
    eligibility_status=None,
    evidence_status=None,
):
    """
    Generate an application strategy using job fit,
    eligibility, and available evidence.

    Insufficient evidence requires manual review.
    Ineligible status always takes precedence.
    """

    priority = determine_application_priority(fit_score)

    # Ineligible jobs must always be skipped.
    if eligibility_status == "Ineligible":
        decision = DECISION_SKIP
        priority = PRIORITY_LOW
        actions = [
            "Do not proceed with this application",
            "Review the employer's location restrictions",
            "Focus on eligible opportunities",
        ]
        reason = (
            "Application not recommended because the job "
            "is marked as ineligible based on location "
            "or work authorization requirements."
        )

    # Uncertain or unknown eligibility requires review.
    elif eligibility_status in ("Uncertain", "Unknown"):
        decision = DECISION_REVIEW

        if eligibility_status == "Uncertain":
            actions = [
                "Verify location eligibility with the employer",
                "Confirm work authorization requirements",
                "Check sponsorship and remote-work policies",
            ]
            reason = (
                "Application requires manual verification "
                "because location or work authorization "
                "eligibility is uncertain."
            )
        else:
            actions = [
                "Verify location and work authorization eligibility",
                "Contact the employer for clarification",
                "Review eligibility before applying",
            ]
            reason = (
                "Eligibility information is unavailable or "
                "unrecognized. Manual verification is required."
            )

    # Insufficient job information must not cause an automatic skip.
    elif evidence_status == "Insufficient Evidence":
        decision = DECISION_REVIEW
        priority = PRIORITY_LOW
        actions = [
            "Review the complete job description",
            "Verify required skills, qualifications, and experience",
            "Reassess fit when sufficient job information is available",
        ]
        reason = (
            "Insufficient job-description evidence is available "
            "to assess the candidate's fit reliably. "
            "Manual review is required before making an application decision."
        )

    # Preserve the existing fit-based behavior.
    else:
        decision = determine_application_decision(fit_score)
        actions = generate_recommended_actions(fit_score)
        reason = generate_strategy_reason(fit_score)

    return {
        "fit_score": fit_score,
        "eligibility_status": eligibility_status,
        "evidence_status": evidence_status,
        "decision": decision,
        "priority": priority,
        "recommended_actions": actions,
        "reason": reason,
    }
