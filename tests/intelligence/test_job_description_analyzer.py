
import pytest

from intelligence.job_description_analyzer import (
    normalize_text,
    extract_skills,
    extract_qualifications,
    extract_qualification_phrases,
    analyze_job_description,
    extract_experience_requirements,
)


def test_normalize_plain_text():
    text = "Python Developer with experience in Machine Learning"

    result = normalize_text(text)

    assert result == text


def test_remove_html_tags():
    text = "<h1>Python Developer</h1><p>Machine Learning Engineer</p>"

    result = normalize_text(text)

    assert result == "Python Developer Machine Learning Engineer"


def test_decode_html_entities():
    text = "Python &amp; C++ &lt;developer&gt;"

    result = normalize_text(text)

    assert result == "Python & C++ <developer>"


def test_normalize_multiple_spaces():
    text = "Python     Developer    with    skills"

    result = normalize_text(text)

    assert result == "Python Developer with skills"


def test_normalize_tabs():
    text = "Python\tDeveloper\tMachine Learning"

    result = normalize_text(text)

    assert result == "Python Developer Machine Learning"


def test_normalize_windows_newlines():
    text = "Python Developer\r\nMachine Learning\r\nEngineer"

    result = normalize_text(text)

    assert result == "Python Developer\nMachine Learning\nEngineer"


def test_remove_excessive_newlines():
    text = "Python Developer\n\n\n\nMachine Learning"

    result = normalize_text(text)

    assert result == "Python Developer\n\nMachine Learning"


def test_strip_leading_and_trailing_whitespace():
    text = "   Python Developer   "

    result = normalize_text(text)

    assert result == "Python Developer"


def test_empty_string():
    result = normalize_text("")

    assert result == ""


def test_whitespace_only_string():
    result = normalize_text("     \n\t   ")

    assert result == ""


@pytest.mark.parametrize("invalid_input", [None, 123, 45.6, [], {}, True])
def test_invalid_input_returns_empty_string(invalid_input):
    result = normalize_text(invalid_input)

    assert result == ""


# ============================================================
# SKILL EXTRACTION TESTS
# ============================================================

def test_extract_programming_skills():
    text = "We require Python, Java, and C++ development experience."

    result = extract_skills(text)

    assert "Python" in result["programming"]
    assert "Java" in result["programming"]
    assert "C++" in result["programming"]


def test_extract_ai_ml_skills():
    text = "Experience in Machine Learning, NLP, and Deep Learning."

    result = extract_skills(text)

    assert "Machine Learning" in result["ai_ml"]
    assert "NLP" in result["ai_ml"]
    assert "Deep Learning" in result["ai_ml"]


def test_extract_embedded_skills():
    text = "Experience with STM32, UART, SPI, and FreeRTOS."

    result = extract_skills(text)

    assert "STM32" in result["embedded_systems"]
    assert "UART" in result["embedded_systems"]
    assert "SPI" in result["embedded_systems"]
    assert "RTOS" in result["embedded_systems"]


def test_extract_electronics_skills():
    text = "Knowledge of RF, DSP, FPGA, VLSI and Antennas."

    result = extract_skills(text)

    assert "RF" in result["electronics_rf"]
    assert "DSP" in result["electronics_rf"]
    assert "FPGA" in result["electronics_rf"]
    assert "VLSI" in result["electronics_rf"]


def test_extract_software_infrastructure_skills():
    text = "Experience with Docker, Linux, SQL, AWS and Git."

    result = extract_skills(text)

    assert "Docker" in result["software_infrastructure"]
    assert "Linux" in result["software_infrastructure"]
    assert "SQL" in result["software_infrastructure"]
    assert "AWS" in result["software_infrastructure"]
    assert "Git" in result["software_infrastructure"]


def test_extract_frameworks_and_tools():
    text = "We use LangChain, PyTorch, TensorFlow and Streamlit."

    result = extract_skills(text)

    assert "LangChain" in result["frameworks_tools"]
    assert "PyTorch" in result["frameworks_tools"]
    assert "TensorFlow" in result["frameworks_tools"]
    assert "Streamlit" in result["frameworks_tools"]


def test_skill_matching_is_case_insensitive():
    text = "PYTHON developer with DOCKER and machine learning experience."

    result = extract_skills(text)

    assert "Python" in result["programming"]
    assert "Docker" in result["software_infrastructure"]
    assert "Machine Learning" in result["ai_ml"]


def test_duplicate_skills_are_not_repeated():
    text = "Python, Python, Python developer with Python experience."

    result = extract_skills(text)

    assert result["programming"].count("Python") == 1


def test_c_does_not_match_inside_communication():
    text = "Strong communication skills are required."

    result = extract_skills(text)

    assert "C" not in result["programming"]


def test_c_and_cpp_are_detected_correctly():
    text = "Experience in C programming and C++ development."

    result = extract_skills(text)

    assert "C" in result["programming"]
    assert "C++" in result["programming"]


def test_empty_description_returns_empty_categories():
    result = extract_skills("")

    assert all(skills == [] for skills in result.values())


def test_html_job_description_skill_extraction():
    text = """
    <h2>Requirements</h2>
    <p>Python, Machine Learning, Docker and Linux experience.</p>
    """

    result = extract_skills(text)

    assert "Python" in result["programming"]
    assert "Machine Learning" in result["ai_ml"]
    assert "Docker" in result["software_infrastructure"]
    assert "Linux" in result["software_infrastructure"]

# ============================================================
# QUALIFICATION EXTRACTION TESTS
# ============================================================

def test_extract_btech_and_be_degrees():
    text = "Candidates must have a B.Tech or B.E. degree."
    result = extract_qualifications(text)

    assert "B.Tech" in result["degrees"]
    assert "B.E." in result["degrees"]


def test_extract_bachelors_and_masters():
    text = "Bachelor's degree required. Master's degree preferred."
    result = extract_qualifications(text)

    assert "Bachelor's" in result["degrees"]
    assert "Master's" in result["degrees"]


def test_extract_branches():
    text = "Candidates from ECE, CSE, or EEE are eligible."
    result = extract_qualifications(text)

    assert "ECE" in result["branches"]
    assert "CSE" in result["branches"]
    assert "EEE" in result["branches"]


def test_extract_education_levels():
    text = "Undergraduate or postgraduate candidates are eligible."
    result = extract_qualifications(text)

    assert "Undergraduate" in result["education_levels"]
    assert "Postgraduate" in result["education_levels"]


def test_extract_certifications():
    text = "AWS, Azure, and Cisco certifications are preferred."
    result = extract_qualifications(text)

    assert "AWS" in result["certifications"]
    assert "Azure" in result["certifications"]
    assert "Cisco" in result["certifications"]


def test_empty_qualification_input():
    result = extract_qualifications("")

    assert result == {
        "degrees": [],
        "branches": [],
        "education_levels": [],
        "certifications": [],
        "qualification_phrases": [],
    }


def test_duplicate_qualifications_are_not_repeated():
    text = "B.Tech B.Tech ECE ECE AWS AWS"
    result = extract_qualifications(text)

    assert result["degrees"].count("B.Tech") == 1
    assert result["branches"].count("ECE") == 1
    assert result["certifications"].count("AWS") == 1


# ============================================================
# QUALIFICATION PHRASE EXTRACTION TESTS
# ============================================================

def test_extract_required_phrases():
    text = "Bachelor's degree required. Must have Python experience."
    result = extract_qualification_phrases(text)

    assert "required" in result["required"]
    assert "Must have" in result["required"]


def test_extract_preferred_phrases():
    text = "Machine learning experience preferred and preferably NLP knowledge."
    result = extract_qualification_phrases(text)

    assert "preferred" in result["preferred"]
    assert "preferably" in result["preferred"]


def test_extract_nice_to_have_phrases():
    text = "AWS is a plus. Docker is nice to have."
    result = extract_qualification_phrases(text)

    assert "a plus" in result["nice_to_have"]
    assert "nice to have" in result["nice_to_have"]


def test_extract_equivalent_phrases():
    text = "Degree or equivalent experience is acceptable."
    result = extract_qualification_phrases(text)

    assert "or equivalent" in result["equivalent"]
    assert "equivalent experience" in result["equivalent"]


def test_phrase_extraction_is_case_insensitive():
    text = "REQUIRED, Preferred, NICE TO HAVE, and MUST HAVE."
    result = extract_qualification_phrases(text)

    assert "REQUIRED" in result["required"]
    assert "Preferred" in result["preferred"]
    assert "NICE TO HAVE" in result["nice_to_have"]
    assert "MUST HAVE" in result["required"]


def test_empty_phrase_input():
    result = extract_qualification_phrases("")

    assert result == {
        "required": [],
        "preferred": [],
        "nice_to_have": [],
        "equivalent": [],
    }


def test_duplicate_phrase_matches_are_removed():
    text = "Required. Required. Preferred. Preferred."
    result = extract_qualification_phrases(text)

    assert len(result["required"]) == 1
    assert len(result["preferred"]) == 1

# ============================================================
# UNIFIED JOB DESCRIPTION ANALYZER TESTS
# ============================================================

def test_unified_job_description_analysis():
    text = """
    AI Engineer

    Bachelor's degree in Computer Science or ECE required.
    Python and Machine Learning experience required.
    AWS certification preferred.
    Docker is nice to have.
    """

    result = analyze_job_description(text)

    # Normalized text
    assert result["normalized_text"]
    assert "AI Engineer" in result["normalized_text"]

    # Skills
    assert result["skills"]

    # Qualifications
    assert result["qualifications"]["degrees"]
    assert result["qualifications"]["branches"]
    assert result["qualifications"]["certifications"]

    # Requirement phrases
    assert result["requirement_phrases"]["required"]
    assert result["requirement_phrases"]["preferred"]
    assert result["requirement_phrases"]["nice_to_have"]

    # Flattened qualification phrases
    assert result["qualifications"]["qualification_phrases"]


def test_unified_analyzer_empty_input():
    result = analyze_job_description("")

    assert result["normalized_text"] == ""
    assert result["skills"] == {}
    assert result["qualifications"]["degrees"] == []
    assert result["qualifications"]["branches"] == []
    assert result["qualifications"]["education_levels"] == []
    assert result["qualifications"]["certifications"] == []
    assert result["qualifications"]["qualification_phrases"] == []

    assert result["requirement_phrases"] == {
        "required": [],
        "preferred": [],
        "nice_to_have": [],
        "equivalent": [],
    }



# ============================================================
# EXPERIENCE REQUIREMENT EXTRACTION TESTS
# ============================================================

def test_extract_single_experience_requirement():
    result = extract_experience_requirements(
        "Requires 5 years of experience."
    )

    assert result["minimum_years"] == 5.0
    assert result["maximum_years"] == 5.0


def test_extract_experience_range():
    result = extract_experience_requirements(
        "Requires 3-5 years of experience."
    )

    assert result["minimum_years"] == 3.0
    assert result["maximum_years"] == 5.0


def test_extract_at_least_experience():
    result = extract_experience_requirements(
        "At least 5 years of professional experience."
    )

    assert result["minimum_years"] == 5.0


def test_extract_plus_years_experience():
    result = extract_experience_requirements(
        "Requires 2+ years of Python experience."
    )

    assert result["minimum_years"] == 2.0


def test_extract_highest_experience_requirement():
    result = extract_experience_requirements(
        """
        Requires 5 years of overall experience.
        Requires 3 years of Machine Learning experience.
        Requires 2 years of Python experience.
        """
    )

    assert result["minimum_years"] == 5.0


def test_empty_experience_input():
    result = extract_experience_requirements("")

    assert result == {
        "minimum_years": None,
        "maximum_years": None,
        "requirements_found": [],
    }


def test_no_experience_requirement():
    result = extract_experience_requirements(
        "Python, SQL and Machine Learning skills required."
    )

    assert result["minimum_years"] is None
    assert result["maximum_years"] is None


def test_extract_post_license_experience():
    result = extract_experience_requirements(
        "10 years post-license experience."
    )

    assert result["minimum_years"] == 10.0


def test_extract_decimal_experience():
    result = extract_experience_requirements(
        "Requires 2.5 years of experience."
    )

    assert result["minimum_years"] == 2.5


def test_extract_or_more_experience():
    result = extract_experience_requirements(
        "Requires 5 or more years of relevant experience."
    )

    assert result["minimum_years"] == 5.0


def test_extract_word_based_experience():
    result = extract_experience_requirements(
        "At least eight years of relevant experience."
    )

    assert result["minimum_years"] == 8.0


def test_extract_word_based_experience_range():
    result = extract_experience_requirements(
        "Three to five years of relevant experience."
    )

    assert result["minimum_years"] == 3.0
    assert result["maximum_years"] == 5.0


def test_extract_minimum_experience_with_or_more():
    result = extract_experience_requirements(
        "5 or more years of experience in product analytics."
    )

    assert result["minimum_years"] == 5.0
