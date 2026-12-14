"""
Central configuration module for Autonomous AI Job Application Agent.

Loads environment variables, defines project configuration,
and provides centralized settings to all project modules.
"""

import os
import json
from pathlib import Path
from dotenv import load_dotenv

# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)


# --------------------------------------------------
# OPTIONAL HR CONTACT DISCOVERY
# --------------------------------------------------

HUNTER_API_KEY = os.getenv("HUNTER_API_KEY", "").strip()
HUNTER_API_TIMEOUT_SECONDS = float(
    os.getenv("HUNTER_API_TIMEOUT_SECONDS", "10")
)


# --------------------------------------------------
# AI CONFIGURATION
# --------------------------------------------------

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

LLM_BATCH_SIZE = int(os.getenv("LLM_BATCH_SIZE", "5"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "3"))
LLM_RETRY_BASE_SECONDS = float(
    os.getenv("LLM_RETRY_BASE_SECONDS", "2")
)
LLM_RETRY_MAX_SECONDS = float(
    os.getenv("LLM_RETRY_MAX_SECONDS", "30")
)
LLM_TOP_N = int(os.getenv("LLM_TOP_N", "50"))
LLM_MAX_DESCRIPTION_CHARS = int(
    os.getenv("LLM_MAX_DESCRIPTION_CHARS", "4000")
)



# --------------------------------------------------
# JOB SEARCH CONFIGURATION
# --------------------------------------------------

JOB_KEYWORDS = [
    keyword.strip()
    for keyword in os.getenv(
        "JOB_KEYWORDS",
        "Python,Machine Learning,AI,Data Analyst"
    ).split(",")
    if keyword.strip()
]

JOB_LOCATION = os.getenv("JOB_LOCATION", "India")

# Maximum number of Arbeitnow API pages fetched per run (hard cap: 10).
ARBEITNOW_MAX_PAGES = int(
    os.getenv("ARBEITNOW_MAX_PAGES", "3")
)


# Youth4work public job API configuration
YOUTH4WORK_ENABLED = (
    os.getenv("YOUTH4WORK_ENABLED", "true").lower() == "true"
)

YOUTH4WORK_QUERIES = [
    item.strip()
    for item in os.getenv(
        "YOUTH4WORK_QUERIES",
        "Python,Machine Learning,AI,Data Analyst"
    ).split(",")
    if item.strip()
]

YOUTH4WORK_CITIES = [
    item.strip()
    for item in os.getenv(
        "YOUTH4WORK_CITIES",
        "Hyderabad,Bengaluru,Chennai,Pune,Mumbai,Delhi"
    ).split(",")
    if item.strip()
]

YOUTH4WORK_TYPES = [
    item.strip()
    for item in os.getenv(
        "YOUTH4WORK_TYPES",
        "full-time,internship,work-from-home"
    ).split(",")
    if item.strip()
]

YOUTH4WORK_MAX_PAGES = int(
    os.getenv("YOUTH4WORK_MAX_PAGES", "2")
)

YOUTH4WORK_MAX_REQUESTS = int(
    os.getenv("YOUTH4WORK_MAX_REQUESTS", "12")
)


# Optional static HTML job portal
HTML_JOB_LISTING_URL = os.getenv(
    "HTML_JOB_LISTING_URL", ""
).strip()

# Optional JavaScript-rendered job portal
PLAYWRIGHT_JOB_LISTING_URL = os.getenv(
    "PLAYWRIGHT_JOB_LISTING_URL", ""
).strip()

# CSS selectors for optional job portals (JSON objects)
def load_css_selectors(env_name: str) -> dict:
    """Load and validate CSS selectors from a JSON environment variable."""

    raw_value = os.getenv(env_name, "").strip()

    if not raw_value:
        return {}

    try:
        selectors = json.loads(raw_value)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{env_name} must contain valid JSON: {error}"
        ) from error

    if not isinstance(selectors, dict):
        raise ValueError(f"{env_name} must be a JSON object.")

    if not all(
        isinstance(key, str)
        and isinstance(value, str)
        and value.strip()
        for key, value in selectors.items()
    ):
        raise ValueError(
            f"{env_name} must contain non-empty string keys and values."
        )

    return selectors


HTML_JOB_SELECTORS = load_css_selectors("HTML_JOB_SELECTORS")

PLAYWRIGHT_JOB_SELECTORS = load_css_selectors(
    "PLAYWRIGHT_JOB_SELECTORS"
)


JOB_TYPE = [
    job_type.strip()
    for job_type in os.getenv(
        "JOB_TYPE",
        "Full-time,Internship"
    ).split(",")
    if job_type.strip()
]

JOB_TYPE = [
    job_type.strip()
    for job_type in os.getenv(
        "JOB_TYPE",
        "Full-time,Internship"
    ).split(",")
    if job_type.strip()
]


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

MAX_APPLY_PER_DAY = int(
    os.getenv("MAX_APPLY_PER_DAY", "5")
)

MIN_RELEVANCE_SCORE = float(
    os.getenv("MIN_RELEVANCE_SCORE", "7.0")
)

DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"

ENABLE_APPLICATION_PREPARATION = (
    os.getenv("ENABLE_APPLICATION_PREPARATION", "false").lower()
    == "true"
)


# --------------------------------------------------
# EMAIL CONFIGURATION
# --------------------------------------------------

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")

REPORT_RECIPIENT_EMAIL = os.getenv(
    "REPORT_RECIPIENT_EMAIL",
    GMAIL_ADDRESS
)

ENABLE_REPORT_EMAIL = (
    os.getenv("ENABLE_REPORT_EMAIL", "false").lower() == "true"
)

MAX_EMAILS_PER_DAY = int(
    os.getenv("MAX_EMAILS_PER_DAY", "5")
)

EMAIL_DELAY_SECONDS = int(
    os.getenv("EMAIL_DELAY_SECONDS", "20")
)

ENABLE_EMAIL_SENDING = (
    os.getenv("ENABLE_EMAIL_SENDING", "false").lower() == "true"
)

EMAIL_SENDER_ADDRESS = GMAIL_ADDRESS

RESUME_PATH = PROJECT_ROOT / "candidate" / "resume.pdf"


# --------------------------------------------------
# SCHEDULER CONFIGURATION
# --------------------------------------------------

SCHEDULE_TIME = os.getenv("SCHEDULE_TIME", "09:00")

TIMEZONE = os.getenv("TIMEZONE", "Asia/Kolkata")


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

DATABASE_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        str(PROJECT_ROOT / "data" / "job_agent.db")
    )
).expanduser()


# --------------------------------------------------
# LOGGING CONFIGURATION
# --------------------------------------------------

LOG_DIRECTORY = PROJECT_ROOT / "logs"

LOG_FILE = LOG_DIRECTORY / "agent.log"


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------


def validate_settings():
    """Validate configuration values before execution."""

    errors = []

    # LLM configuration
    if LLM_BATCH_SIZE < 1:
        errors.append("LLM_BATCH_SIZE must be at least 1.")

    if LLM_MAX_RETRIES < 1:
        errors.append("LLM_MAX_RETRIES must be at least 1.")

    if LLM_RETRY_BASE_SECONDS < 0:
        errors.append("LLM_RETRY_BASE_SECONDS cannot be negative.")

    if LLM_RETRY_MAX_SECONDS <= 0:
        errors.append("LLM_RETRY_MAX_SECONDS must be greater than 0.")


    if LLM_TOP_N < 1:
        errors.append("LLM_TOP_N must be at least 1.")

    if LLM_MAX_DESCRIPTION_CHARS < 100:
        errors.append(
            "LLM_MAX_DESCRIPTION_CHARS must be at least 100."
        )

    if not 1 <= ARBEITNOW_MAX_PAGES <= 10:
        errors.append(
            "ARBEITNOW_MAX_PAGES must be between 1 and 10."
        )

    if not 1 <= YOUTH4WORK_MAX_PAGES <= 5:
        errors.append(
            "YOUTH4WORK_MAX_PAGES must be between 1 and 5."
        )

    if not 1 <= YOUTH4WORK_MAX_REQUESTS <= 30:
        errors.append(
            "YOUTH4WORK_MAX_REQUESTS must be between 1 and 30."
        )

    if YOUTH4WORK_ENABLED and not YOUTH4WORK_QUERIES:
        errors.append("YOUTH4WORK_QUERIES cannot be empty when enabled.")

    if YOUTH4WORK_ENABLED and not YOUTH4WORK_CITIES:
        errors.append("YOUTH4WORK_CITIES cannot be empty when enabled.")

    if YOUTH4WORK_ENABLED and not YOUTH4WORK_TYPES:
        errors.append("YOUTH4WORK_TYPES cannot be empty when enabled.")

    # Application configuration
    if MAX_APPLY_PER_DAY < 0:
        errors.append("MAX_APPLY_PER_DAY cannot be negative.")

    if MAX_EMAILS_PER_DAY < 0:
        errors.append("MAX_EMAILS_PER_DAY cannot be negative.")

    if EMAIL_DELAY_SECONDS < 0:
        errors.append("EMAIL_DELAY_SECONDS cannot be negative.")

    if not 0 <= MIN_RELEVANCE_SCORE <= 10:
        errors.append(
            "MIN_RELEVANCE_SCORE must be between 0 and 10."
        )

    if errors:
        raise ValueError(
            "Configuration validation failed:\n"
            + "\n".join(errors)
        )

    return True
