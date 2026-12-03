
"""
Job Description Analyzer
Phase 17.2 - Job Description Analysis

Text normalization utilities.
"""

import re
from html import unescape
from typing import Any


def normalize_text(text: Any) -> str:
    """
    Clean and normalize raw job description text.

    Handles:
    - HTML tags
    - HTML entities
    - Excess whitespace
    - Newline normalization
    - Invalid/empty inputs
    """

    if not isinstance(text, str):
        return ""

    if not text.strip():
        return ""

    # Remove actual HTML tags first
    text = re.sub(r"<[^>]+>", " ", text)

    # Decode HTML entities afterward
    text = unescape(text)

    # Normalize newlines
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Replace tabs and repeated whitespace
    text = re.sub(r"[ \t]+", " ", text)

    # Remove excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Trim leading/trailing whitespace
    return text.strip()


# ============================================================
# SKILL DICTIONARY V1
# ============================================================

SKILL_CATEGORIES = {
    "programming": [
        "Python", "C", "C++", "C#", "Java",
        "JavaScript", "TypeScript", "Go", "Rust",
        "PHP", "Ruby", "Kotlin", "Swift",
        "MATLAB", "R", "Verilog", "SystemVerilog",
        "VHDL", "Assembly",
    ],

    "ai_ml": [
        "Machine Learning", "Deep Learning",
        "Artificial Intelligence", "NLP",
        "Natural Language Processing", "Computer Vision",
        "Generative AI", "LLM", "RAG",
        "Prompt Engineering", "Fine-Tuning",
        "Reinforcement Learning", "Neural Networks",
        "Data Science", "Data Analytics",
        "Supervised Learning", "Unsupervised Learning",
    ],

    "embedded_systems": [
        "Embedded Systems", "STM32", "ESP32", "Arduino",
        "ARM", "ARM Cortex", "RTOS", "FreeRTOS",
        "Embedded C", "Embedded C++",
        "UART", "USART", "SPI", "I2C",
        "CAN", "CAN Bus", "GPIO", "PWM",
        "ADC", "DAC", "Interrupts",
        "Microcontrollers", "Microprocessors",
        "Firmware Development", "Device Drivers",
    ],

    "electronics_rf": [
        "Electronics", "Digital Electronics", "Analog Electronics",
        "Circuit Design", "PCB Design", "RF",
        "Radio Frequency", "Microwave", "Antennas",
        "Antenna Design", "DSP", "Digital Signal Processing",
        "FPGA", "VLSI", "ASIC", "RTL Design",
        "Signal Processing", "Wireless Communication",
        "Communication Systems", "Satellite Communication",
        "Radar", "S-Parameters", "VSWR",
        "Transmission Lines", "Power Electronics",
        "Control Systems", "MATLAB Simulink",
    ],

    "software_infrastructure": [
        "Git", "GitHub", "GitLab",
        "Docker", "Kubernetes",
        "Linux", "Unix", "Windows",
        "SQL", "MySQL", "PostgreSQL", "MongoDB",
        "Redis", "AWS", "Azure", "Google Cloud",
        "REST API", "REST APIs", "API Development",
        "CI/CD", "DevOps", "Networking",
        "TCP/IP", "Computer Networks",
        "Cloud Computing", "Microservices",
    ],

    "frameworks_tools": [
        "LangChain", "LangGraph", "Haystack",
        "PyTorch", "TensorFlow", "Scikit-learn",
        "Keras", "Hugging Face", "Transformers",
        "ChromaDB", "Pinecone", "FAISS",
        "OpenCV", "React", "Angular", "Node.js",
        "Django", "Flask", "FastAPI", "Streamlit",
        "Jupyter", "NumPy", "Pandas",
        "Matplotlib", "Vivado", "Cadence Virtuoso",
        "Keil", "Proteus", "Simulink",
        "Multisim", "Wireshark", "Jenkins",
    ],
}


# ============================================================
# SKILL ALIASES
# ============================================================


SKILL_ALIASES = {
    "Natural Language Processing": "NLP",
    "REST APIs": "REST API",
    "CAN Bus": "CAN",
    "FreeRTOS": "RTOS",
    "ARM Cortex": "ARM",
    "Digital Signal Processing": "DSP",
    "Radio Frequency": "RF",
}



# ============================================================
# SKILL MATCHING
# ============================================================

def _build_skill_pattern(skill: str) -> re.Pattern:
    """
    Build a case-insensitive pattern with safe word boundaries.

    Special handling prevents:
    - C from matching C++
    - C from matching C#
    - Skills matching inside larger words
    """

    escaped_skill = re.escape(skill)

    if skill == "C":
        pattern = r"(?<![a-zA-Z0-9])C(?![a-zA-Z0-9+#])"

    elif skill == "R":
        pattern = r"(?<![a-zA-Z0-9])R(?![a-zA-Z0-9])"

    else:
        pattern = rf"(?<![a-zA-Z0-9]){escaped_skill}(?![a-zA-Z0-9])"

    return re.compile(pattern, re.IGNORECASE)


def extract_skills(text: str) -> dict:
    """
    Extract known skills from job description text.

    Returns skills grouped by category.
    Matching is case-insensitive and boundary-aware.
    """

    normalized_text = normalize_text(text)

    results = {
        category: []
        for category in SKILL_CATEGORIES
    }

    if not normalized_text:
        return results

    # Canonical skills are stored in a set to prevent duplicates.
    detected_skills = set()

    # Sort longer skills first to reduce ambiguous matching.
    all_skills = sorted(
        {
            skill
            for skills in SKILL_CATEGORIES.values()
            for skill in skills
        },
        key=len,
        reverse=True,
    )

    for skill in all_skills:
        pattern = _build_skill_pattern(skill)

        if pattern.search(normalized_text):
            canonical_skill = SKILL_ALIASES.get(skill, skill)
            detected_skills.add(canonical_skill)

    # Put each detected skill into its appropriate category.
    for category, skills in SKILL_CATEGORIES.items():
        for skill in skills:
            canonical_skill = SKILL_ALIASES.get(skill, skill)

            if canonical_skill in detected_skills:
                if canonical_skill not in results[category]:
                    results[category].append(canonical_skill)

    return results


# ============================================================
# QUALIFICATION DICTIONARY V1
# ============================================================

DEGREE_PATTERNS = {
    "B.Tech": [
        r"\bB\.?\s*Tech\b",
        r"\bBTech\b",
        r"\bBachelor of Technology\b",
    ],

    "B.E.": [
        r"\bB\.\s*E\.?\b",
        r"\bBachelor of Engineering\b",
    ],

    "B.Sc.": [
        r"\bB\.?\s*Sc\.?\b",
        r"\bBachelor of Science\b",
    ],

    "BCA": [
        r"\bBCA\b",
        r"\bBachelor of Computer Applications\b",
    ],

    "Bachelor's": [
        r"\bBachelor(?:'s)?\s+degree\b",
        r"\bBachelor(?:'s)?\b",
    ],

    "M.Tech": [
        r"\bM\.?\s*Tech\b",
        r"\bMTech\b",
        r"\bMaster of Technology\b",
    ],

    "M.E.": [
        r"\bM\.?\s*E\.?\b",
        r"\bMaster of Engineering\b",
    ],

    "M.Sc.": [
        r"\bM\.?\s*Sc\.?\b",
        r"\bMaster of Science\b",
    ],

    "Master's": [
        r"\bMaster(?:'s)?\s+degree\b",
        r"\bMaster(?:'s)?\b",
    ],

    "PhD": [
        r"\bPh\.?\s*D\.?\b",
        r"\bPhD\b",
        r"\bDoctorate\b",
        r"\bDoctoral degree\b",
    ],

    "Diploma": [
        r"\bDiploma\b",
    ],

    "Associate degree": [
        r"\bAssociate(?:'s)?\s+degree\b",
    ],
}


BRANCH_PATTERNS = {
    "CSE": [
        r"\bcomputer science\b",
        r"\bCS\b",
        r"\bCSE\b",
        r"\bcomputer science and engineering\b",
    ],


    "ECE": [
        r"\belectronics and communication\b",
        r"\bECE\b",
        r"\belectronics communication\b",
    ],

    "EEE": [
        r"\belectrical and electronics\b",
        r"\bEEE\b",
    ],

    "Electrical": [
        r"\belectrical engineering\b",
    ],

    "Mechanical": [
        r"\bmechanical engineering\b",
        r"\bmechanical\b",
    ],

    "Civil": [
        r"\bcivil engineering\b",
    ],

    "Computer Engineering": [
        r"\bcomputer engineering\b",
    ],

    "Instrumentation": [
        r"\binstrumentation engineering\b",
        r"\binstrumentation\b",
    ],

    "Aerospace": [
        r"\baerospace engineering\b",
        r"\baeronautical engineering\b",
    ],

    "Chemical": [
        r"\bchemical engineering\b",
    ],

    "Mathematics": [
        r"\bmathematics\b",
        r"\bmath\b",
    ],

    "Physics": [
        r"\bphysics\b",
    ],

    "Statistics": [
        r"\bstatistics\b",
    ],
}


EDUCATION_LEVEL_PATTERNS = {
    "Undergraduate": [
        r"\bundergraduate\b",
        r"\bbachelor\b",
        r"\bB\.?\s*Tech\b",
        r"\bBTech\b",
        r"\bB\.\s*E\.?\b",
        r"\bB\.?\s*Sc\.?\b",
        r"\bBCA\b",
    ],

    "Postgraduate": [
        r"\bpostgraduate\b",
        r"\bmaster\b",
        r"\bM\.?\s*Tech\b",
        r"\bMTech\b",
        r"\bM\.?\s*E\.?\b",
        r"\bM\.?\s*Sc\.?\b",
    ],

    "Doctoral": [
        r"\bPh\.?\s*D\.?\b",
        r"\bPhD\b",
        r"\bdoctorate\b",
        r"\bdoctoral\b",
    ],

    "Diploma": [
        r"\bdiploma\b",
    ],
}


CERTIFICATION_PATTERNS = {
    "AWS": [
        r"\bAWS\b",
        r"\bAmazon Web Services\b",
    ],

    "Azure": [
        r"\bAzure\b",
        r"\bMicrosoft Certified\b",
    ],

    "Google Cloud": [
        r"\bGoogle Cloud\b",
        r"\bGCP\b",
    ],

    "Cisco": [
        r"\bCisco\b",
        r"\bCCNA\b",
        r"\bCCNP\b",
    ],

    "PMP": [
        r"\bPMP\b",
        r"\bProject Management Professional\b",
    ],

    "Security": [
        r"\bSecurity Certification\b",
        r"\bCEH\b",
        r"\bCISSP\b",
    ],

    "Professional Certification": [
        r"\bProfessional Certification\b",
        r"\bRelevant Certifications?\b",
        r"\bIndustry Certifications?\b",
    ],
}


# ============================================================
# QUALIFICATION EXTRACTION ENGINE
# ============================================================

def _extract_pattern_matches(text: str, patterns: dict) -> list:
    """
    Extract dictionary keys when any associated regex pattern matches.
    Matching is case-insensitive and duplicate-safe.
    """
    matches = []

    for label, regex_patterns in patterns.items():
        for pattern in regex_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                matches.append(label)
                break

    return matches


def extract_qualifications(text: str) -> dict:
    """
    Extract educational qualifications from a job description.

    Returns:
        degrees
        branches
        education_levels
        certifications
        qualification_phrases
    """

    normalized_text = normalize_text(text)

    result = {
        "degrees": [],
        "branches": [],
        "education_levels": [],
        "certifications": [],
        "qualification_phrases": [],
    }

    if not normalized_text:
        return result

    result["degrees"] = _extract_pattern_matches(
        normalized_text,
        DEGREE_PATTERNS,
    )

    result["branches"] = _extract_pattern_matches(
        normalized_text,
        BRANCH_PATTERNS,
    )

    result["education_levels"] = _extract_pattern_matches(
        normalized_text,
        EDUCATION_LEVEL_PATTERNS,
    )

    result["certifications"] = _extract_pattern_matches(
        normalized_text,
        CERTIFICATION_PATTERNS,
    )

    return result

# ============================================================
# QUALIFICATION PHRASE PATTERNS
# ============================================================

QUALIFICATION_PHRASE_PATTERNS = {
    "required": [
        r"\brequired\b",
        r"\bmandatory\b",
        r"\bmust have\b",
        r"\bminimum requirement\b",
    ],

    "preferred": [
        r"\bpreferred\b",
        r"\bpreferably\b",
        r"\bdesirable\b",
    ],

    "nice_to_have": [
        r"\bnice to have\b",
        r"\ba plus\b",
        r"\bbonus\b",
        r"\boptional\b",
    ],

    "equivalent": [
        r"\bor equivalent\b",
        r"\bor its equivalent\b",
        r"\bequivalent experience\b",
    ],
}

# ============================================================
# QUALIFICATION PHRASE EXTRACTION ENGINE
# ============================================================

def extract_qualification_phrases(text: str) -> dict:
    """
    Extract qualification requirement phrases from a job description.

    Categories:
        required
        preferred
        nice_to_have
        equivalent

    Returns matched phrases, preserving their original wording.
    """

    normalized_text = normalize_text(text)

    result = {
        "required": [],
        "preferred": [],
        "nice_to_have": [],
        "equivalent": [],
    }

    if not normalized_text:
        return result

    for category, patterns in QUALIFICATION_PHRASE_PATTERNS.items():
        matches = []

        for pattern in patterns:
            for match in re.finditer(
                pattern,
                normalized_text,
                re.IGNORECASE,
            ):
                phrase = match.group(0).strip()

                if phrase.lower() not in [
                    existing.lower() for existing in matches
                ]:
                    matches.append(phrase)

        result[category] = matches

    return result


# ============================================================
# EXPERIENCE REQUIREMENT EXTRACTION ENGINE
# ============================================================

EXPERIENCE_PATTERNS = [
    # Ranges: 3-5 years, 3 to 5 years
    r"\b(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*"
    r"\+?\s*years?\b",

    # Single values: 5+ years, at least 5 years, minimum 5 years
    r"\b(?:at\s+least|minimum\s+of|minimum|min\.?)\s+"
    r"(\d+(?:\.\d+)?)\s*\+?\s*years?\b",

    r"\b(\d+(?:\.\d+)?)\s*\+\s*years?\b",

    # General single values: 5 years of experience
    r"\b(\d+(?:\.\d+)?)\s+years?\b",
]





def extract_experience_requirements(text: str) -> dict:
    """
    Extract experience requirements from a job description.

    Supports numeric and word-based experience values,
    explicit ranges, minimum requirements, plus expressions,
    and common text-encoding artifacts.
    """

    normalized_text = normalize_text(text)

    result = {
        "minimum_years": None,
        "maximum_years": None,
        "requirements_found": [],
    }

    if not normalized_text:
        return result

    number_words = {
        "one": 1, "two": 2, "three": 3, "four": 4,
        "five": 5, "six": 6, "seven": 7, "eight": 8,
        "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
        "thirteen": 13, "fourteen": 14, "fifteen": 15,
        "sixteen": 16, "seventeen": 17, "eighteen": 18,
        "nineteen": 19, "twenty": 20,
    }

    def convert_number(value):
        value = value.lower()

        if value in number_words:
            return float(number_words[value])

        return float(value)

    matches = []
    occupied_spans = []

    number_pattern = (
        r"(?:\d+(?:\.\d+)?|"
        + "|".join(number_words.keys())
        + r")"
    )

    # Allow common encoding artifacts after "years".
    years_pattern = r"years?(?:â|Â)?\b"

    # 1. Extract ranges first.
    range_pattern = (
        rf"\b({number_pattern})\s*(?:-|–|—|to)\s*"
        rf"({number_pattern})\s*\+?\s*{years_pattern}"
    )

    for match in re.finditer(
        range_pattern,
        normalized_text,
        re.IGNORECASE,
    ):
        minimum = convert_number(match.group(1))
        maximum = convert_number(match.group(2))

        if maximum >= minimum:
            matches.append({
                "minimum": minimum,
                "maximum": maximum,
                "text": match.group(0),
            })

            occupied_spans.append(match.span())

    # 2. Extract single-value requirements.
    single_patterns = [
        # Minimum requirements.
        rf"\b(?:at\s+least|minimum\s+of|minimum|min\.?)\s+"
        rf"({number_pattern})\s*\+?\s*{years_pattern}",

        # Plus and "or more" requirements.
        rf"\b({number_pattern})\s*(?:\+\s*|or\s+more\s*)"
        rf"{years_pattern}",

        # General numeric and word-based requirements.
        rf"\b({number_pattern})\s+{years_pattern}",
    ]

    for pattern in single_patterns:
        for match in re.finditer(
            pattern,
            normalized_text,
            re.IGNORECASE,
        ):
            if any(
                start <= match.start() and match.end() <= end
                for start, end in occupied_spans
            ):
                continue

            value = convert_number(match.group(1))

            matches.append({
                "minimum": value,
                "maximum": value,
                "text": match.group(0),
            })

            occupied_spans.append(match.span())

    if not matches:
        return result

    # 3. Select the highest minimum requirement.
    selected = max(
        matches,
        key=lambda item: item["minimum"],
    )

    result["minimum_years"] = selected["minimum"]
    result["maximum_years"] = selected["maximum"]

    result["requirements_found"] = [
        item["text"] for item in matches
    ]

    return result






# ============================================================
# UNIFIED JOB DESCRIPTION ANALYZER
# ============================================================

def analyze_job_description(text: str) -> dict:
    """
    Run all Job Description Analyzer components.

    Components:
        1. Text normalization
        2. Skill extraction
        3. Qualification extraction
        4. Qualification phrase extraction
    """

    normalized_text = normalize_text(text)

    result = {
        "normalized_text": normalized_text,
            "skills": {},
            "qualifications": {
                "degrees": [],
                "branches": [],
                "education_levels": [],
                "certifications": [],
                "qualification_phrases": [],
            },
            "requirement_phrases": {
                "required": [],
                "preferred": [],
                "nice_to_have": [],
                "equivalent": [],
            },
            "experience": {
                "minimum_years": None,
                "maximum_years": None,
                "requirements_found": [],
            },
        }

    if not normalized_text:
        return result

    result["skills"] = extract_skills(normalized_text)

    result["experience"] = extract_experience_requirements(
        normalized_text
    )

    qualifications = extract_qualifications(normalized_text)

    qualifications["qualification_phrases"] = (
        extract_qualification_phrases(normalized_text)
    )

    result["qualifications"] = qualifications

    result["requirement_phrases"] = (
        extract_qualification_phrases(normalized_text)
    )

    return result
