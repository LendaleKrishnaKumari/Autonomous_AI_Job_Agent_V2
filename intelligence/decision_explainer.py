
"""
Decision Explainer

Generates structured, evidence-based explanations
for job eligibility decisions.
"""


def generate_decision_explanation(
    location_eligibility: dict,
) -> dict:
    """
    Generate an explainable summary of a job eligibility decision.

    The function uses existing analyzer results and does not
    independently change the eligibility status.
    """

    status = location_eligibility.get(
        "status",
        "Uncertain",
    )

    reason = location_eligibility.get(
        "reason",
        "Eligibility information is insufficient.",
    )

    remote_status = location_eligibility.get(
        "remote_status",
        "not_specified",
    )

    sponsorship_status = location_eligibility.get(
        "sponsorship_status",
        "sponsorship_unspecified",
    )

    hiring_status = location_eligibility.get(
        "hiring_status",
        "hiring_country_unspecified",
    )

    evidence_found = []
    missing_evidence = []
    recommended_actions = []

    # 1. Location eligibility evidence
    if status == "Eligible":
        evidence_found.append(
            "The existing eligibility analyzer considers "
            "the job compatible with candidate work authorization."
        )

    elif status == "Ineligible":
        evidence_found.append(
            "The existing eligibility analyzer identified "
            "a work-location or authorization restriction."
        )

    else:
        evidence_found.append(
            "The job location and candidate authorization "
            "were evaluated, but eligibility remains unconfirmed."
        )

    # 2. Remote-work evidence
    if remote_status == "worldwide_remote":
        evidence_found.append(
            "Worldwide remote work is mentioned in the job description."
        )

    elif remote_status == "country_restricted_remote":
        evidence_found.append(
            "Remote work is restricted to a particular country."
        )

    elif remote_status == "region_restricted_remote":
        evidence_found.append(
            "Remote work is restricted to a particular region."
        )

    elif remote_status == "onsite_or_hybrid":
        evidence_found.append(
            "The job description indicates onsite or hybrid work."
        )

    elif remote_status == "remote_unspecified":
        evidence_found.append(
            "Remote work is mentioned, but its geographic scope is unclear."
        )

        missing_evidence.append(
            "The geographic scope of remote work is not confirmed."
        )

        recommended_actions.append(
            "Confirm the work arrangement and whether remote work is permitted from India."
        )

    else:
        missing_evidence.append(
            "The job description does not establish a clear work arrangement."
        )

        recommended_actions.append(
            "Confirm whether the employer permits remote, hybrid, or onsite work."
        )

    # 3. Sponsorship evidence
    if sponsorship_status == "sponsorship_available":
        evidence_found.append(
            "Visa or work authorization sponsorship is mentioned as available."
        )

    elif sponsorship_status == "sponsorship_unavailable":
        evidence_found.append(
            "The job description indicates that sponsorship is unavailable."
        )

    else:
        missing_evidence.append(
            "Visa sponsorship availability is not confirmed."
        )

        recommended_actions.append(
            "Ask the employer whether visa or work authorization sponsorship is available."
        )

    # 4. Employer hiring eligibility
    if hiring_status == "hiring_country_confirmed":
        evidence_found.append(
            "The employer explicitly confirms hiring in the candidate's country."
        )

    elif hiring_status == "hiring_country_excluded":
        evidence_found.append(
            "The employer explicitly excludes hiring in the candidate's country."
        )

    else:
        missing_evidence.append(
            "Employer hiring eligibility in the candidate's country is not confirmed."
        )

        recommended_actions.append(
            "Confirm whether the employer can legally employ candidates in the candidate's country."
        )

    # 5. Decision-specific explanation
    if status == "Eligible":
        summary = (
            "The existing eligibility analyzer considers this job eligible "
            "based on the available work authorization evidence."
        )

    elif status == "Ineligible":
        summary = (
            "The existing eligibility analyzer considers this job ineligible "
            "because of an identified employment or authorization restriction."
        )

    else:
        summary = (
            "This job requires manual review because available evidence "
            "does not establish employment eligibility."
        )

        recommended_actions.append(
            "Verify the missing eligibility information before applying."
        )

    return {
        "status": status,
        "summary": summary,
        "original_reason": reason,
        "evidence_found": evidence_found,
        "missing_evidence": missing_evidence,
        "recommended_actions": list(dict.fromkeys(recommended_actions)),
    }
