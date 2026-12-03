import pytest

from intelligence.job_fit_analyzer import (
    JOB_FIT_WEIGHTS,
    calculate_weighted_fit_score,
    calculate_skills_fit_score,
    calculate_qualification_fit_score,
    calculate_experience_fit_score,
    calculate_project_relevance_score,
    classify_job_fit_score,
    analyze_job_fit,
    normalize_degree,
    assess_experience_status,
    assess_qualification_status,
)


def test_job_fit_weights_sum_to_one():
    assert sum(JOB_FIT_WEIGHTS.values()) == pytest.approx(1.0)


def test_calculate_weighted_fit_score():
    result = calculate_weighted_fit_score(
        skills_score=80,
        qualifications_score=100,
        experience_score=60,
        project_relevance_score=90,
    )

    assert result == 82.5


def test_calculate_weighted_fit_score_all_zero():
    result = calculate_weighted_fit_score(
        skills_score=0,
        qualifications_score=0,
        experience_score=0,
        project_relevance_score=0,
    )

    assert result == 0.0


def test_calculate_weighted_fit_score_all_hundred():
    result = calculate_weighted_fit_score(
        skills_score=100,
        qualifications_score=100,
        experience_score=100,
        project_relevance_score=100,
    )

    assert result == 100.0


def test_calculate_weighted_fit_score_rounds_to_two_decimals():
    result = calculate_weighted_fit_score(
        skills_score=81.25,
        qualifications_score=72.50,
        experience_score=66.75,
        project_relevance_score=91.25,
    )

    assert isinstance(result, float)
    assert round(result, 2) == result


def test_calculate_skills_fit_score_full_match():
    skill_gap_summary = {
        "overall_match_percentage": 100.0,
    }

    result = calculate_skills_fit_score(skill_gap_summary)

    assert result == 100.0


def test_calculate_skills_fit_score_partial_match():
    skill_gap_summary = {
        "overall_match_percentage": 75.5,
    }

    result = calculate_skills_fit_score(skill_gap_summary)

    assert result == 75.5


def test_calculate_skills_fit_score_no_match():
    skill_gap_summary = {
        "overall_match_percentage": 0.0,
    }

    result = calculate_skills_fit_score(skill_gap_summary)

    assert result == 0.0


def test_calculate_skills_fit_score_missing_percentage():
    skill_gap_summary = {}

    result = calculate_skills_fit_score(skill_gap_summary)

    assert result == 0.0


def test_calculate_qualification_fit_score_full_match():
    job_qualifications = {
        "degrees": ["B.Tech"],
        "branches": ["Electronics and Communication Engineering"],
        "education_levels": ["Bachelor"],
        "certifications": ["Python Certification"],
    }

    candidate_education = {
        "degree": "B.Tech",
        "branch": "Electronics and Communication Engineering",
        "education_level": "Bachelor",
    }

    candidate_certifications = ["Python Certification"]

    result = calculate_qualification_fit_score(
        job_qualifications,
        candidate_education,
        candidate_certifications,
    )

    assert result == 100.0


def test_calculate_qualification_fit_score_partial_match():
    job_qualifications = {
        "degrees": ["B.Tech"],
        "branches": ["Computer Science"],
    }

    candidate_education = {
        "degree": "B.Tech",
        "branch": "Electronics and Communication Engineering",
    }

    result = calculate_qualification_fit_score(
        job_qualifications,
        candidate_education,
    )

    assert result == 50.0


def test_calculate_qualification_fit_score_degree_mismatch():
    job_qualifications = {
        "degrees": ["M.Tech"],
    }

    candidate_education = {
        "degree": "B.Tech",
    }

    result = calculate_qualification_fit_score(
        job_qualifications,
        candidate_education,
    )

    assert result == 0.0


def test_calculate_qualification_fit_score_certification_partial_match():
    job_qualifications = {
        "certifications": ["AWS", "Azure", "Python"],
    }

    candidate_education = {}

    candidate_certifications = ["AWS", "Python"]

    result = calculate_qualification_fit_score(
        job_qualifications,
        candidate_education,
        candidate_certifications,
    )

    assert result == 66.67


def test_calculate_qualification_fit_score_no_requirements():
    job_qualifications = {}

    candidate_education = {
        "degree": "B.Tech",
        "branch": "ECE",
    }

    result = calculate_qualification_fit_score(
        job_qualifications,
        candidate_education,
    )

    assert result == 100.0


def test_calculate_qualification_fit_score_case_insensitive():
    job_qualifications = {
        "degrees": ["B.TECH"],
        "branches": ["ELECTRONICS AND COMMUNICATION ENGINEERING"],
    }

    candidate_education = {
        "degree": "b.tech",
        "branch": "electronics and communication engineering",
    }

    result = calculate_qualification_fit_score(
        job_qualifications,
        candidate_education,
    )

    assert result == 100.0


def test_calculate_experience_fit_score_meets_requirement():
    result = calculate_experience_fit_score(
        required_years=2,
        candidate_years=2,
    )

    assert result == 100.0


def test_calculate_experience_fit_score_exceeds_requirement():
    result = calculate_experience_fit_score(
        required_years=2,
        candidate_years=5,
    )

    assert result == 100.0


def test_calculate_experience_fit_score_partial_match():
    result = calculate_experience_fit_score(
        required_years=2,
        candidate_years=1,
    )

    assert result == 50.0


def test_calculate_experience_fit_score_no_experience():
    result = calculate_experience_fit_score(
        required_years=2,
        candidate_years=0,
    )

    assert result == 0.0


def test_calculate_experience_fit_score_no_requirement():
    result = calculate_experience_fit_score(
        required_years=0,
        candidate_years=0,
    )

    assert result == 100.0


def test_calculate_experience_fit_score_rounds_to_two_decimals():
    result = calculate_experience_fit_score(
        required_years=3,
        candidate_years=1,
    )

    assert result == 33.33


def test_project_relevance_full_match():
    result = calculate_project_relevance_score(
        job_skills=["Python", "Machine Learning", "RAG"],
        candidate_projects=[
            {"skills": ["Python", "Machine Learning", "RAG"]}
        ],
    )
    assert result == 100.0


def test_project_relevance_partial_match():
    result = calculate_project_relevance_score(
        job_skills=["Python", "Machine Learning", "RAG", "NLP"],
        candidate_projects=[
            {"skills": ["Python", "Machine Learning"]}
        ],
    )
    assert result == 50.0


def test_project_relevance_no_match():
    result = calculate_project_relevance_score(
        job_skills=["Python", "Machine Learning"],
        candidate_projects=[
            {"skills": ["C++", "Embedded C"]}
        ],
    )
    assert result == 0.0


def test_project_relevance_no_job_skills():
    result = calculate_project_relevance_score(
        job_skills=[],
        candidate_projects=[
            {"skills": ["Python"]}
        ],
    )
    assert result == 100.0


def test_project_relevance_no_projects():
    result = calculate_project_relevance_score(
        job_skills=["Python"],
        candidate_projects=[],
    )
    assert result == 0.0


def test_project_relevance_case_insensitive():
    result = calculate_project_relevance_score(
        job_skills=["PYTHON", "Machine Learning"],
        candidate_projects=[
            {"skills": ["python", "machine learning"]}
        ],
    )
    assert result == 100.0


def test_classify_job_fit_score_excellent():
    assert classify_job_fit_score(90) == "Excellent Fit"


def test_classify_job_fit_score_good():
    assert classify_job_fit_score(75) == "Good Fit"


def test_classify_job_fit_score_moderate():
    assert classify_job_fit_score(60) == "Moderate Fit"


def test_classify_job_fit_score_low():
    assert classify_job_fit_score(40) == "Low Fit"


def test_classify_job_fit_score_boundary():
    assert classify_job_fit_score(85) == "Excellent Fit"
    assert classify_job_fit_score(70) == "Good Fit"
    assert classify_job_fit_score(55) == "Moderate Fit"


def test_analyze_job_fit_returns_complete_result():
    result = analyze_job_fit(
        skill_gap_summary={"overall_match_percentage": 80},
        job_qualifications={},
        candidate_education={},
        candidate_certifications=[],
        required_years=2,
        candidate_years=1,
        job_skills=["Python", "Machine Learning"],
        candidate_projects=[
            {"skills": ["Python"]}
        ],
    )

    assert "overall_score" in result
    assert "fit_category" in result
    assert "score_breakdown" in result
    assert "weights" in result


def test_analyze_job_fit_calculates_weighted_score():
    result = analyze_job_fit(
        skill_gap_summary={"overall_match_percentage": 80},
        job_qualifications={},
        candidate_education={},
        candidate_certifications=[],
        required_years=2,
        candidate_years=1,
        job_skills=["Python", "Machine Learning"],
        candidate_projects=[
            {"skills": ["Python"]}
        ],
    )

    assert result["overall_score"] == 66.0


def test_analyze_job_fit_returns_correct_category():
    result = analyze_job_fit(
        skill_gap_summary={"overall_match_percentage": 100},
        job_qualifications={},
        candidate_education={},
        candidate_certifications=[],
        required_years=0,
        candidate_years=0,
        job_skills=["Python"],
        candidate_projects=[
            {"skills": ["Python"]}
        ],
    )

    assert result["overall_score"] == 100.0
    assert result["evidence_coverage"] == 55.0
    assert result["evidence_status"] == "Insufficient Evidence"
    assert result["fit_category"] == "Insufficient Evidence"

def test_analyze_job_fit_with_sufficient_evidence():
    result = analyze_job_fit(
        skill_gap_summary={"overall_match_percentage": 100},
        job_qualifications={"degrees": ["B.Tech"]},
        candidate_education={"degree": "B.Tech"},
        candidate_certifications=[],
        required_years=2,
        candidate_years=2,
        job_skills=["Python"],
        candidate_projects=[
            {"skills": ["Python"]}
        ],
    )

    assert result["evidence_coverage"] == 100.0
    assert result["evidence_status"] == "Sufficient Evidence"
    assert result["fit_category"] == "Excellent Fit"

def test_analyze_job_fit_score_breakdown():
    result = analyze_job_fit(
        skill_gap_summary={"overall_match_percentage": 60},
        job_qualifications={},
        candidate_education={},
        candidate_certifications=[],
        required_years=2,
        candidate_years=1,
        job_skills=["Python", "Machine Learning"],
        candidate_projects=[
            {"skills": ["Python"]}
        ],
    )

    assert result["score_breakdown"]["skills"] == 60.0
    assert result["score_breakdown"]["qualifications"] is None
    assert result["score_breakdown"]["experience"] == 50.0
    assert result["score_breakdown"]["project_relevance"] == 50.0



def test_calculate_qualification_fit_score_be_matches_btech():
    result = calculate_qualification_fit_score(
        job_qualifications={"degrees": ["B.E."]},
        candidate_education={"degree": "B.Tech"},
    )

    assert result == 100.0


def test_calculate_qualification_fit_score_btech_matches_be():
    result = calculate_qualification_fit_score(
        job_qualifications={"degrees": ["B.Tech"]},
        candidate_education={"degree": "B.E."},
    )

    assert result == 100.0



def test_assess_experience_status_not_specified():
    assert assess_experience_status(None, 0.0) == "Not Specified"


def test_assess_experience_status_meets_requirement():
    assert assess_experience_status(2.0, 2.0) == "Meets Requirement"


def test_assess_experience_status_exceeds_requirement():
    assert assess_experience_status(2.0, 3.0) == "Meets Requirement"


def test_assess_experience_status_below_requirement():
    assert assess_experience_status(2.0, 1.0) == "Below Requirement"



def test_assess_qualification_status_not_specified():
    assert assess_qualification_status(
        {},
        {"degree": "B.Tech"},
    ) == "Not Specified"


def test_assess_qualification_status_meets_requirements():
    assert assess_qualification_status(
        {
            "degrees": ["B.E."],
            "education_levels": ["Bachelor"],
        },
        {
            "degree": "B.Tech",
            "education_level": "Bachelor",
        },
    ) == "Meets Requirements"


def test_assess_qualification_status_partially_meets():
    assert assess_qualification_status(
        {
            "degrees": ["B.Tech"],
            "branches": ["Computer Science"],
        },
        {
            "degree": "B.Tech",
            "branch": "Electronics and Communication Engineering",
        },
    ) == "Partially Meets"


def test_assess_qualification_status_does_not_meet():
    assert assess_qualification_status(
        {"degrees": ["M.Tech"]},
        {"degree": "B.Tech"},
    ) == "Does Not Meet"


def test_assess_qualification_status_missing_certification():
    assert assess_qualification_status(
        {"certifications": ["AWS", "Azure"]},
        {},
        ["AWS"],
    ) == "Partially Meets"
