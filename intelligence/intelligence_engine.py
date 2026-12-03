"""
Intelligence Integration Engine

Orchestrates the existing Intelligence modules to generate
unified job intelligence reports.
"""

from database.db_manager import get_all_jobs
from intelligence.candidate_profile_analyzer import (
    analyze_candidate_profile,
    extract_candidate_skill_list,
)
from intelligence.job_description_analyzer import analyze_job_description
from intelligence.skill_gap_analyzer import generate_skill_gap_summary
from intelligence.job_fit_analyzer import analyze_job_fit
from intelligence.application_strategy import generate_application_strategy
from intelligence.preparation_engine import generate_preparation_plan
from intelligence.location_eligibility_analyzer import assess_job_eligibility
from intelligence.decision_explainer import generate_decision_explanation


def normalize_degree(degree):
    if not degree:
        return ""
    degree = degree.strip().lower().replace(".", "")
    degree_mapping = {
        "be": "bachelor_engineering",
        "b e": "bachelor_engineering",
        "btech": "bachelor_engineering",
        "b tech": "bachelor_engineering",
        "bachelor of engineering": "bachelor_engineering",
        "bachelor of technology": "bachelor_engineering",
    }
    return degree_mapping.get(degree, degree)


def normalize_qualification_inputs(job_qualifications, candidate_education):
    normalized_qualifications = dict(job_qualifications)
    normalized_education = dict(candidate_education)

    required_degrees = job_qualifications.get("degrees", [])
    if required_degrees:
        candidate_degree = candidate_education.get("degree", "")
        normalized_qualifications["degrees"] = [
            candidate_degree
            if normalize_degree(required_degree) == normalize_degree(candidate_degree)
            else required_degree
            for required_degree in required_degrees
        ]

    required_branches = job_qualifications.get("branches", [])
    if required_branches:
        candidate_branch = candidate_education.get("branch", "")
        normalized_qualifications["branches"] = [
            candidate_branch
            if str(required_branch).strip().lower() == "engineering"
            else required_branch
            for required_branch in required_branches
        ]

    candidate_degree = normalize_degree(candidate_education.get("degree", ""))
    if candidate_degree == "bachelor_engineering":
        normalized_education["education_level"] = "Undergraduate"

    return normalized_qualifications, normalized_education


def load_candidate_context(profile_path=None):
    """Load candidate profile and prepare reusable context for job analysis."""
    profile = (
        analyze_candidate_profile(profile_path)
        if profile_path else analyze_candidate_profile()
    )
    categorized_skills = profile.get("skills", {})
    return {
        "profile": profile,
        "work_authorization": profile.get("work_authorization", {}),
        "skills": categorized_skills,
        "unified_skills": profile.get(
            "unified_skills", extract_candidate_skill_list(categorized_skills)
        ),
        "education": profile.get("education", {}),
        "certifications": profile.get("certifications", []),
        "experience": profile.get("experience", []),
        "projects": profile.get("projects", []),
        "candidate_years": 0.0,
    }


def analyze_single_job(job, candidate_context):
    """Generate complete intelligence analysis for a single job."""
    job = dict(job)
    description = job.get("description", "")
    job_analysis = analyze_job_description(description)

    job_skills = job_analysis.get("skills", {})
    job_qualifications = job_analysis.get("qualifications", {})
    job_experience = job_analysis.get("experience", {})
    # Preserve None: missing experience is unknown, not zero years required.
    required_years = job_experience.get("minimum_years")

    normalized_qualifications, normalized_education = normalize_qualification_inputs(
        job_qualifications, candidate_context["education"]
    )

    all_job_skills = [
        skill
        for skills in job_skills.values()
        if isinstance(skills, list)
        for skill in skills
    ]

    skill_gap = generate_skill_gap_summary(
        job_skills, candidate_context["skills"]
    )
    missing_skills = skill_gap.get("missing_skills", [])

    job_fit = analyze_job_fit(
        skill_gap_summary=skill_gap,
        job_qualifications=normalized_qualifications,
        candidate_education=normalized_education,
        candidate_certifications=candidate_context["certifications"],
        required_years=required_years,
        candidate_years=candidate_context["candidate_years"],
        job_skills=all_job_skills,
        candidate_projects=candidate_context["projects"],
    )
    fit_score = job_fit["overall_score"]

    work_authorization = candidate_context.get("work_authorization", {})
    location_eligibility = assess_job_eligibility(
        job_location=job.get("location"),
        description=description,
        authorized_countries=work_authorization.get("authorized_countries", []),
        requires_sponsorship_outside_authorized_countries=work_authorization.get(
            "requires_sponsorship_outside_authorized_countries", True
        ),
    )
    decision_explanation = generate_decision_explanation(location_eligibility)

    application_strategy = generate_application_strategy(
        fit_score,
        eligibility_status=location_eligibility.get("status"),
        evidence_status=job_fit.get("evidence_status"),
    )
    preparation_plan = generate_preparation_plan(
        missing_skills, candidate_context["projects"]
    )

    project_recommendations = []
    for project in candidate_context["projects"]:
        project_name = (
            project.get("name", "Unnamed Project")
            if isinstance(project, dict) else str(project)
        )
        project_recommendations.append(
            f"Highlight {project_name} when discussing relevant experience"
        )
    preparation_plan["Projects to Highlight"] = project_recommendations

    return {
        "job": {
            "id": job.get("id"),
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "source": job.get("source"),
            "job_url": job.get("job_url"),
        },
        "job_analysis": job_analysis,
        "skill_gap": skill_gap,
        "job_fit": job_fit,
        "location_eligibility": location_eligibility,
        "decision_explanation": decision_explanation,
        "application_strategy": application_strategy,
        "preparation_plan": preparation_plan,
    }
