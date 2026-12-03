"""
Candidate Profile Analyzer

Loads and validates structured candidate profile data.
"""

import json
from pathlib import Path
from typing import Any


DEFAULT_PROFILE_PATH = Path("candidate/profile.json")


def load_candidate_profile(
    profile_path: str | Path = DEFAULT_PROFILE_PATH,
) -> dict[str, Any]:
    """
    Load candidate profile from a JSON file.

    Returns:
        dict: Candidate profile data.

    Raises:
        FileNotFoundError: If the profile file does not exist.
        ValueError: If the JSON is invalid or the profile structure is invalid.
    """

    path = Path(profile_path)

    if not path.exists():
        raise FileNotFoundError(f"Candidate profile not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as file:
            profile = json.load(file)

    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in candidate profile: {exc}") from exc

    if not isinstance(profile, dict):
        raise ValueError("Candidate profile must be a JSON object.")

    validate_candidate_profile(profile)

    return profile

def validate_candidate_profile(profile: dict[str, Any]) -> bool:
    """
    Validate the structure of a candidate profile.

    Returns:
        True if the profile structure is valid.
    """

    required_sections = {
        "personal_info": dict,
        "education": dict,
        "skills": dict,
        "experience": list,
        "projects": list,
        "certifications": list,
        "preferences": dict,
    }

    for section, expected_type in required_sections.items():
        if section not in profile:
            raise ValueError(f"Missing profile section: {section}")

        if not isinstance(profile[section], expected_type):
            raise ValueError(
                f"Invalid type for '{section}': "
                f"expected {expected_type.__name__}"
            )

    return True

def normalize_candidate_skills(
    skills: dict[str, Any],
) -> dict[str, list[str]]:
    """
    Normalize candidate skills by category.

    - Removes extra whitespace
    - Removes empty entries
    - Ignores non-string values
    - Removes duplicates case-insensitively
    """

    normalized_skills = {}

    for category, skill_list in skills.items():
        if not isinstance(skill_list, list):
            continue

        cleaned_skills = []
        seen_skills = set()

        for skill in skill_list:
            if not isinstance(skill, str):
                continue

            skill = skill.strip()

            if not skill:
                continue

            skill_key = skill.lower()

            if skill_key in seen_skills:
                continue

            seen_skills.add(skill_key)
            cleaned_skills.append(skill)

        normalized_skills[category] = cleaned_skills

    return normalized_skills

def analyze_candidate_profile(
    profile_path: str | Path = DEFAULT_PROFILE_PATH,
) -> dict[str, Any]:
    """
    Load and analyze candidate profile.

    Returns a normalized candidate profile with categorized
    and unified skills.
    """

    profile = load_candidate_profile(profile_path)

    analyzed_profile = profile.copy()

    analyzed_profile["skills"] = normalize_candidate_skills(
        profile["skills"]
    )

    analyzed_profile["unified_skills"] = extract_candidate_skill_list(
        analyzed_profile["skills"]
    )

    return analyzed_profile

def extract_candidate_skill_list(
    categorized_skills: dict[str, list[str]],
) -> list[str]:
    """
    Flatten categorized candidate skills into a unified list.

    Removes duplicates case-insensitively while preserving order.
    """

    unified_skills = []
    seen_skills = set()

    for skills in categorized_skills.values():
        if not isinstance(skills, list):
            continue

        for skill in skills:
            if not isinstance(skill, str):
                continue

            skill = skill.strip()

            if not skill:
                continue

            skill_key = skill.lower()

            if skill_key in seen_skills:
                continue

            seen_skills.add(skill_key)
            unified_skills.append(skill)

    return unified_skills
