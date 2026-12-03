"""
Configuration validation tests.
"""

from config import settings


def test_default_settings():
    print("=" * 50)
    print("CONFIGURATION TEST")
    print("=" * 50)

    print(f"Project Root: {settings.PROJECT_ROOT}")
    print(f"Job Keywords: {settings.JOB_KEYWORDS}")
    print(f"Job Location: {settings.JOB_LOCATION}")
    print(f"Job Types: {settings.JOB_TYPE}")
    print(f"Max Applications/Day: {settings.MAX_APPLY_PER_DAY}")
    print(f"Minimum Relevance Score: {settings.MIN_RELEVANCE_SCORE}")
    print(f"Dry Run: {settings.DRY_RUN}")
    print(f"Database Path: {settings.DATABASE_PATH}")
    print(f"Log File: {settings.LOG_FILE}")

    assert isinstance(settings.JOB_KEYWORDS, list)
    assert isinstance(settings.JOB_TYPE, list)
    assert isinstance(settings.MAX_APPLY_PER_DAY, int)
    assert isinstance(settings.MIN_RELEVANCE_SCORE, float)
    assert isinstance(settings.DRY_RUN, bool)

    assert settings.DRY_RUN is True
    assert 0 <= settings.MIN_RELEVANCE_SCORE <= 10
    assert settings.MAX_APPLY_PER_DAY >= 0

    assert settings.validate_settings() is True

    print("\nAll configuration tests passed!")


if __name__ == "__main__":
    test_default_settings()
