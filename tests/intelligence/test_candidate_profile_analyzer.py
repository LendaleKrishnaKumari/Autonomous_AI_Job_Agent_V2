from intelligence.candidate_profile_analyzer import (
    load_candidate_profile,
    validate_candidate_profile,
    normalize_candidate_skills,
    analyze_candidate_profile,
    extract_candidate_skill_list,
)
from typing import Any

def test_load_candidate_profile():
    profile = load_candidate_profile()

    assert isinstance(profile, dict)
    assert "education" in profile
    assert "skills" in profile
    assert "experience" in profile
    assert "projects" in profile
    assert "preferences" in profile


def test_profile_contains_candidate_skills():
    profile = load_candidate_profile()

    assert profile["skills"]
    assert "programming" in profile["skills"]
    assert "Python" in profile["skills"]["programming"]


def test_profile_contains_education():
    profile = load_candidate_profile()

    assert profile["education"]["degree"] == "B.Tech"
    assert profile["education"]["branch"] == "Electronics and Communication Engineering"



import pytest

from intelligence.candidate_profile_analyzer import validate_candidate_profile


def test_validate_candidate_profile_success():
    profile = load_candidate_profile()

    assert validate_candidate_profile(profile) is True


def test_validate_candidate_profile_missing_section():
    profile = load_candidate_profile()
    profile.pop("skills")

    with pytest.raises(ValueError, match="Missing profile section: skills"):
        validate_candidate_profile(profile)


def test_validate_candidate_profile_wrong_type():
    profile = load_candidate_profile()
    profile["projects"] = "invalid"

    with pytest.raises(ValueError, match="Invalid type for 'projects'"):
        validate_candidate_profile(profile)

# ============================================================
# CANDIDATE SKILL NORMALIZATION TESTS
# ============================================================

def test_normalize_candidate_skills_trims_whitespace():
    skills = {
        "programming": [" Python ", "C++  ", "  C"]
    }

    result = normalize_candidate_skills(skills)

    assert result["programming"] == ["Python", "C++", "C"]


def test_normalize_candidate_skills_removes_duplicates():
    skills = {
        "programming": ["Python", "python", "PYTHON", "C++"]
    }

    result = normalize_candidate_skills(skills)

    assert result["programming"] == ["Python", "C++"]


def test_normalize_candidate_skills_removes_empty_entries():
    skills = {
        "programming": ["Python", "", "   ", "C"]
    }

    result = normalize_candidate_skills(skills)

    assert result["programming"] == ["Python", "C"]


def test_normalize_candidate_skills_ignores_non_string_values():
    skills = {
        "programming": ["Python", 123, None, True, "C"]
    }

    result = normalize_candidate_skills(skills)

    assert result["programming"] == ["Python", "C"]


def test_normalize_candidate_skills_ignores_invalid_categories():
    skills = {
        "programming": ["Python", "C"],
        "invalid_category": "not a list"
    }

    result = normalize_candidate_skills(skills)

    assert result == {
        "programming": ["Python", "C"]
    }


def test_normalize_candidate_skills_empty_input():
    result = normalize_candidate_skills({})

    assert result == {}

# ============================================================
# UNIFIED CANDIDATE PROFILE ANALYZER TESTS
# ============================================================

def test_analyze_candidate_profile():
    result = analyze_candidate_profile()

    assert isinstance(result, dict)
    assert result["education"]["degree"] == "B.Tech"
    assert result["skills"]["programming"]
    assert "Python" in result["skills"]["programming"]


def test_analyze_candidate_profile_normalizes_skills():
    result = analyze_candidate_profile()

    for category, skills in result["skills"].items():
        assert len(skills) == len(set(skill.lower() for skill in skills))
        assert all(skill == skill.strip() for skill in skills)


def test_extract_candidate_skill_list_flattens_categories():
    categorized_skills = {
        "programming": ["C", "C++", "Python"],
        "ai_ml": ["Machine Learning", "RAG"],
    }

    result = extract_candidate_skill_list(categorized_skills)

    assert result == ["C", "C++", "Python", "Machine Learning", "RAG"]


def test_extract_candidate_skill_list_removes_duplicates():
    categorized_skills = {
        "programming": ["Python", "C++"],
        "ai_ml": ["python", "Machine Learning"],
    }

    result = extract_candidate_skill_list(categorized_skills)

    assert result == ["Python", "C++", "Machine Learning"]


def test_extract_candidate_skill_list_trims_whitespace():
    categorized_skills = {
        "programming": [" Python ", " C++ "],
        "ai_ml": ["  RAG  "],
    }

    result = extract_candidate_skill_list(categorized_skills)

    assert result == ["Python", "C++", "RAG"]


def test_extract_candidate_skill_list_ignores_invalid_values():
    categorized_skills = {
        "programming": ["Python", "", "   ", None, 123],
        "ai_ml": ["RAG"],
    }

    result = extract_candidate_skill_list(categorized_skills)

    assert result == ["Python", "RAG"]


def test_extract_candidate_skill_list_skips_invalid_categories():
    categorized_skills = {
        "programming": ["Python"],
        "ai_ml": None,
        "electronics": "Verilog",
    }

    result = extract_candidate_skill_list(categorized_skills)

    assert result == ["Python"]


def test_extract_candidate_skill_list_empty_input():
    result = extract_candidate_skill_list({})

    assert result == []

def test_analyze_candidate_profile_returns_unified_skills():
    profile = analyze_candidate_profile()

    assert "unified_skills" in profile
    assert isinstance(profile["unified_skills"], list)
    assert len(profile["unified_skills"]) > 0

def test_analyze_candidate_profile_unified_skills_match_categories():
    profile = analyze_candidate_profile()

    expected_skills = extract_candidate_skill_list(
        profile["skills"]
    )

    assert profile["unified_skills"] == expected_skills
