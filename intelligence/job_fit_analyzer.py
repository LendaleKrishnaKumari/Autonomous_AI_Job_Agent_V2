# Job Fit scoring weights

SKILLS_WEIGHT = 0.40
QUALIFICATION_WEIGHT = 0.25
EXPERIENCE_WEIGHT = 0.20
PROJECT_RELEVANCE_WEIGHT = 0.15

JOB_FIT_WEIGHTS = {
    "skills": SKILLS_WEIGHT,
    "qualifications": QUALIFICATION_WEIGHT,
    "experience": EXPERIENCE_WEIGHT,
    "project_relevance": PROJECT_RELEVANCE_WEIGHT,
}

def calculate_weighted_fit_score(
    skills_score: float,
    qualifications_score: float,
    experience_score: float,
    project_relevance_score: float,
) -> float:
    """
    Calculate the overall weighted job fit score.

    Each component score must be between 0 and 100.
    """

    weighted_score = (
        (skills_score * SKILLS_WEIGHT)
        + (qualifications_score * QUALIFICATION_WEIGHT)
        + (experience_score * EXPERIENCE_WEIGHT)
        + (project_relevance_score * PROJECT_RELEVANCE_WEIGHT)
    )

    return round(weighted_score, 2)


def calculate_skills_fit_score(skill_gap_summary: dict) -> float:
    """
    Calculate skills fit score using the skill gap analysis result.
    """

    match_percentage = skill_gap_summary.get(
        "overall_match_percentage", 0.0
    )

    return round(float(match_percentage), 2)



def normalize_degree(degree: str) -> str:
    """
    Normalize equivalent engineering degree names.
    """

    normalized = str(degree or "").strip().lower()
    normalized = normalized.replace(".", "").replace(" ", "")

    degree_aliases = {
        "btech": "bachelor_engineering",
        "be": "bachelor_engineering",
        "bachelorofengineering": "bachelor_engineering",
        "bacheloroftechnology": "bachelor_engineering",
    }

    return degree_aliases.get(normalized, normalized)


def calculate_qualification_fit_score(
    job_qualifications: dict,
    candidate_education: dict,
    candidate_certifications: list[str] | None = None,
) -> float:
    """
    Calculate qualification fit score based on educational requirements.

    Evaluates degree, branch, education level, and certifications.
    """

    candidate_certifications = candidate_certifications or []

    checks = []

    qualification_mapping = {
        "degrees": candidate_education.get("degree", ""),
        "branches": candidate_education.get("branch", ""),
        "education_levels": candidate_education.get("education_level", ""),
    }

    for category, candidate_value in qualification_mapping.items():
        required_values = job_qualifications.get(category, [])

        if not required_values:
            continue

        required_normalized = {
            str(value).strip().lower()
            for value in required_values
            if value
        }

        if category == "degrees":
            required_normalized = {
                normalize_degree(value)
                for value in required_values
                if value
            }

            candidate_normalized = normalize_degree(candidate_value)
        else:
            candidate_normalized = str(candidate_value).strip().lower()

        checks.append(
            1.0 if candidate_normalized in required_normalized else 0.0
        )

    required_certifications = job_qualifications.get(
        "certifications", []
    )

    if required_certifications:
        candidate_certifications_normalized = {
            str(cert).strip().lower()
            for cert in candidate_certifications
            if cert
        }

        certification_matches = sum(
            1
            for cert in required_certifications
            if str(cert).strip().lower()
            in candidate_certifications_normalized
        )

        certification_score = (
            certification_matches / len(required_certifications)
        )

        checks.append(certification_score)

    # No qualification requirements means no qualification penalty.
    if not checks:
        return 100.0

    return round((sum(checks) / len(checks)) * 100, 2)


def calculate_experience_fit_score(
    required_years: float,
    candidate_years: float,
) -> float:
    """
    Calculate experience fit score based on required and candidate experience.

    If no experience is required, return 100.
    If the candidate meets or exceeds the requirement, return 100.
    Otherwise, calculate proportional experience match.
    """

    if required_years <= 0:
        return 100.0

    if candidate_years >= required_years:
        return 100.0

    if candidate_years < 0:
        candidate_years = 0.0

    score = (candidate_years / required_years) * 100

    return round(score, 2)


def calculate_project_relevance_score(
    job_skills,
    candidate_projects,
):
    """
    Calculate project relevance based on overlap between
    job skills and candidate project technologies/skills.
    """

    if not job_skills:
        return 100.0

    if not candidate_projects:
        return 0.0

    job_skill_set = {
        skill.lower().strip()
        for skill in job_skills
        if skill
    }

    project_skill_set = set()

    for project in candidate_projects:
        skills = project.get("skills") or project.get("skills_demonstrated", [])

        for skill in skills:
            if skill:
                project_skill_set.add(skill.lower().strip())

    if not project_skill_set:
        return 0.0

    matched_skills = job_skill_set.intersection(project_skill_set)

    score = (len(matched_skills) / len(job_skill_set)) * 100

    return round(score, 2)


def classify_job_fit_score(score):
    """Classify the overall job fit score."""

    if score >= 85:
        return "Excellent Fit"
    elif score >= 70:
        return "Good Fit"
    elif score >= 55:
        return "Moderate Fit"
    else:
        return "Low Fit"



def assess_experience_status(
    required_years: float | None,
    candidate_years: float,
) -> str:
    """
    Assess candidate experience against job requirements.
    """

    if required_years is None or required_years <= 0:
        return "Not Specified"

    if candidate_years >= required_years:
        return "Meets Requirement"

    return "Below Requirement"



def assess_qualification_status(
    job_qualifications: dict,
    candidate_education: dict,
    candidate_certifications: list[str] | None = None,
) -> str:
    """
    Assess candidate qualifications against job requirements.
    """

    candidate_certifications = candidate_certifications or []

    checks = []

    qualification_mapping = {
        "degrees": candidate_education.get("degree", ""),
        "branches": candidate_education.get("branch", ""),
        "education_levels": candidate_education.get("education_level", ""),
    }

    for category, candidate_value in qualification_mapping.items():
        required_values = job_qualifications.get(category, [])

        if not required_values:
            continue

        required_normalized = {
            normalize_degree(value) if category == "degrees"
            else str(value).strip().lower()
            for value in required_values
            if value
        }

        candidate_normalized = (
            normalize_degree(candidate_value)
            if category == "degrees"
            else str(candidate_value).strip().lower()
        )

        checks.append(candidate_normalized in required_normalized)

    required_certifications = job_qualifications.get("certifications", [])

    if required_certifications:
        candidate_normalized = {
            str(cert).strip().lower()
            for cert in candidate_certifications
            if cert
        }

        matched = sum(
            1
            for cert in required_certifications
            if str(cert).strip().lower() in candidate_normalized
        )

        if matched == len(required_certifications):
            checks.append(True)
        elif matched > 0:
            checks.append(None)
        else:
            checks.append(False)

    if not checks:
        return "Not Specified"

    if all(check is True for check in checks):
        return "Meets Requirements"

    if any(check is True or check is None for check in checks):
        return "Partially Meets"

    return "Does Not Meet"





# Minimum proportion of the original scoring evidence required for a fit category.
MIN_EVIDENCE_COVERAGE = 60.0


def _has_qualification_requirements(job_qualifications: dict) -> bool:
    categories = ("degrees", "branches", "education_levels", "certifications")
    return any(
        isinstance(job_qualifications.get(category), (list, tuple, set))
        and any(value for value in job_qualifications.get(category, []))
        for category in categories
    )


def calculate_evidence_weighted_fit_score(scores: dict) -> tuple[float, dict]:
    """Calculate a score using only components supported by evidence."""
    available = {
        name: (score, JOB_FIT_WEIGHTS[name])
        for name, score in scores.items()
        if name in JOB_FIT_WEIGHTS and score is not None
    }

    if not available:
        return 0.0, {}

    total_weight = sum(weight for _, weight in available.values())

    effective_weights = {
        name: round(weight / total_weight, 4)
        for name, (_, weight) in available.items()
    }

    score = sum(
        component_score * effective_weights[name]
        for name, (component_score, _) in available.items()
    )

    return round(score, 2), effective_weights


def analyze_job_fit(
    skill_gap_summary,
    job_qualifications,
    candidate_education,
    candidate_certifications,
    required_years,
    candidate_years,
    job_skills,
    candidate_projects,
):
    """Generate a complete evidence-aware job fit analysis."""

    skills_score = calculate_skills_fit_score(skill_gap_summary)

    qualifications_score = (
        calculate_qualification_fit_score(
            job_qualifications,
            candidate_education,
            candidate_certifications,
        )
        if _has_qualification_requirements(job_qualifications)
        else None
    )

    experience_score = (
        calculate_experience_fit_score(required_years, candidate_years)
        if required_years is not None and required_years > 0
        else None
    )

    project_score = (
        calculate_project_relevance_score(job_skills, candidate_projects)
        if job_skills
        else None
    )

    score_breakdown = {
        "skills": skills_score,
        "qualifications": qualifications_score,
        "experience": experience_score,
        "project_relevance": project_score,
    }

    overall_score, effective_weights = calculate_evidence_weighted_fit_score(
        score_breakdown
    )

    evidence_coverage = round(
        sum(
            JOB_FIT_WEIGHTS[name]
            for name, score in score_breakdown.items()
            if score is not None
        ) * 100,
        2,
    )

    evidence_status = (
        "Sufficient Evidence"
        if evidence_coverage >= MIN_EVIDENCE_COVERAGE
        else "Insufficient Evidence"
    )

    fit_category = (
        classify_job_fit_score(overall_score)
        if evidence_status == "Sufficient Evidence"
        else "Insufficient Evidence"
    )

    experience_status = assess_experience_status(
        required_years,
        candidate_years,
    )

    qualification_status = assess_qualification_status(
        job_qualifications,
        candidate_education,
        candidate_certifications,
    )

    return {
        "overall_score": overall_score,
        "fit_category": fit_category,
        "evidence_coverage": evidence_coverage,
        "evidence_status": evidence_status,
        "assessment_status": {
            "experience": experience_status,
            "qualifications": qualification_status,
        },
        "score_breakdown": score_breakdown,
        "weights": JOB_FIT_WEIGHTS,
        "effective_weights": effective_weights,
    }
