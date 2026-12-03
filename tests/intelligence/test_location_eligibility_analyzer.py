
import pytest

from intelligence.location_eligibility_analyzer import normalize_location
from intelligence.location_eligibility_analyzer import assess_location_compatibility
from intelligence.location_eligibility_analyzer import detect_remote_work
from intelligence.location_eligibility_analyzer import detect_sponsorship
from intelligence.location_eligibility_analyzer import detect_work_authorization_requirement
from intelligence.location_eligibility_analyzer import assess_job_eligibility
from intelligence.location_eligibility_analyzer import detect_country_hiring_eligibility
from intelligence.location_eligibility_analyzer import detect_country_residence_restriction



def test_normalize_location_lowercase():
    assert normalize_location("US Only") == "us only"


def test_normalize_location_removes_extra_spaces():
    assert normalize_location("  North America  ") == "north america"


def test_normalize_location_worldwide():
    assert normalize_location("Worldwide") == "worldwide"


def test_normalize_location_none():
    assert normalize_location(None) == "unknown"


def test_normalize_location_empty_string():
    assert normalize_location("") == "unknown"


def test_normalize_location_whitespace():
    assert normalize_location("   ") == "unknown"



from intelligence.location_eligibility_analyzer import classify_location


def test_classify_worldwide_location():
    assert classify_location("Worldwide") == "worldwide"


def test_classify_country_location():
    assert classify_location("US Only") == "country"


def test_classify_region_location():
    assert classify_location("Europe") == "region"


def test_classify_specific_location():
    assert classify_location("New York") == "specific_location"


def test_classify_unknown_location():
    assert classify_location(None) == "unknown"


def test_classify_canada_location():
    assert classify_location("Canada Only") == "country"


def test_classify_asia_location():
    assert classify_location("Asia") == "region"



def test_worldwide_job_is_location_compatible():
    assert assess_location_compatibility("Worldwide", "India") == "Compatible"


def test_asia_job_is_location_compatible():
    assert assess_location_compatibility("Asia", "India") == "Compatible"


def test_us_only_job_is_incompatible():
    assert assess_location_compatibility("US Only", "India") == "Incompatible"


def test_canada_only_job_is_incompatible():
    assert assess_location_compatibility("Canada Only", "India") == "Incompatible"


def test_europe_job_is_uncertain():
    assert assess_location_compatibility("Europe", "India") == "Uncertain"


def test_unknown_job_location_is_uncertain():
    assert assess_location_compatibility(None, "India") == "Uncertain"


def test_specific_city_location_is_uncertain():
    assert assess_location_compatibility("New York", "India") == "Uncertain"




def test_detect_worldwide_remote():
    assert detect_remote_work(
        "This is a remote worldwide position."
    ) == "worldwide_remote"


def test_detect_work_from_anywhere():
    assert detect_remote_work(
        "You can work from anywhere."
    ) == "worldwide_remote"


def test_detect_us_restricted_remote():
    assert detect_remote_work(
        "This is a US-based remote position."
    ) == "country_restricted_remote"


def test_detect_canada_restricted_remote():
    assert detect_remote_work(
        "Remote within Canada."
    ) == "country_restricted_remote"


def test_detect_region_restricted_remote():
    assert detect_remote_work(
        "Remote within Europe."
    ) == "region_restricted_remote"


def test_detect_unspecified_remote():
    assert detect_remote_work(
        "We offer a remote working environment."
    ) == "remote_unspecified"


def test_detect_hybrid_work():
    assert detect_remote_work(
        "This position follows a hybrid work model."
    ) == "onsite_or_hybrid"


def test_detect_onsite_work():
    assert detect_remote_work(
        "Employees are required to work on-site."
    ) == "onsite_or_hybrid"


def test_detect_missing_description():
    assert detect_remote_work(None) == "not_specified"


def test_detect_no_work_arrangement():
    assert detect_remote_work(
        "We are looking for a Python developer."
    ) == "not_specified"



def test_detect_remote_not_allowed():
    assert detect_remote_work(
        "This role is not remote."
    ) == "onsite_or_hybrid"


def test_detect_no_remote_work():
    assert detect_remote_work(
        "No remote work is available."
    ) == "onsite_or_hybrid"


def test_detect_remote_work_unavailable():
    assert detect_remote_work(
        "Remote work is not available."
    ) == "onsite_or_hybrid"


def test_detect_remote_work_not_permitted():
    assert detect_remote_work(
        "Remote work is not permitted."
    ) == "onsite_or_hybrid"


def test_detect_us_work_authorization_restriction():
    assert detect_remote_work(
        "Applicants must have US work authorization."
    ) == "country_restricted_remote"


def test_detect_us_based_requirement():
    assert detect_remote_work(
        "Candidates must be based in the United States."
    ) == "country_restricted_remote"


def test_detect_sponsorship_available():
    assert detect_sponsorship(
        "Visa sponsorship available for qualified candidates."
    ) == "sponsorship_available"


def test_detect_will_sponsor():
    assert detect_sponsorship(
        "The company will sponsor eligible candidates."
    ) == "sponsorship_available"


def test_detect_sponsorship_unavailable():
    assert detect_sponsorship(
        "Visa sponsorship is not available."
    ) == "sponsorship_unavailable"


def test_detect_no_visa_sponsorship():
    assert detect_sponsorship(
        "We do not offer visa sponsorship."
    ) == "sponsorship_unavailable"


def test_detect_sponsorship_unspecified():
    assert detect_sponsorship(
        "We are looking for a Python developer."
    ) == "sponsorship_unspecified"


def test_detect_missing_sponsorship_description():
    assert detect_sponsorship(
        None
    ) == "sponsorship_unspecified"


def test_detect_us_work_authorization_required():
    assert detect_work_authorization_requirement(
        "Applicants must have United States work authorization."
    ) == "authorization_required"


def test_detect_authorized_to_work_in_us():
    assert detect_work_authorization_requirement(
        "Candidates must be authorized to work in the US."
    ) == "authorization_required"


def test_detect_canada_work_authorization():
    assert detect_work_authorization_requirement(
        "Applicants must have Canada work authorization."
    , country="Canada") == "authorization_required"


def test_detect_uk_work_authorization():
    assert detect_work_authorization_requirement(
        "Candidates must be eligible to work in the United Kingdom.",
        country="United Kingdom"
    ) == "authorization_required"


def test_detect_authorization_not_required():
    assert detect_work_authorization_requirement(
        "United States work authorization is not required."
    ) == "authorization_not_required"


def test_detect_authorization_unspecified():
    assert detect_work_authorization_requirement(
        "We are hiring a Python developer."
    ) == "authorization_unspecified"


def test_authorization_country_mismatch():
    assert detect_work_authorization_requirement(
        "Candidates must be authorized to work in the US.",
        country="Canada"
    ) == "authorization_unspecified"


def test_authorization_not_required_alternate_wording():
    assert detect_work_authorization_requirement(
        "No US work authorization required."
    ) == "authorization_not_required"


def test_authorization_with_html_description():
    assert detect_work_authorization_requirement(
        "<p>Candidates must be authorized to work in the US.</p>"
    ) == "authorization_required"


def test_authorization_with_empty_description():
    assert detect_work_authorization_requirement(
        ""
    ) == "authorization_unspecified"


def test_job_eligibility_worldwide_remote():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description="This is a remote worldwide position.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_job_eligibility_us_only_without_sponsorship():
    result = assess_job_eligibility(
        job_location="US Only",
        description="Must be based in the United States. No visa sponsorship.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


def test_job_eligibility_us_only_with_sponsorship():
    result = assess_job_eligibility(
        job_location="US Only",
        description="Must be based in the United States. Visa sponsorship available.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_job_eligibility_unknown_location():
    result = assess_job_eligibility(
        job_location=None,
        description=None,
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_worldwide_remote_without_country_confirmation_is_uncertain():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description="This is a remote worldwide position.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_worldwide_remote_without_country_confirmation_is_uncertain():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description="This is a remote worldwide position.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_onsite_job_with_compatible_location_is_uncertain():
    result = assess_job_eligibility(
        job_location="India",
        description="This is an onsite position.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_detect_india_hiring_confirmed():
    result = detect_country_hiring_eligibility(
        "We currently hire employees in India.",
        country="India",
    )

    assert result == "hiring_country_confirmed"


def test_detect_india_hiring_excluded():
    result = detect_country_hiring_eligibility(
        "We do not hire employees in India.",
        country="India",
    )

    assert result == "hiring_country_excluded"


def test_worldwide_remote_does_not_confirm_india_hiring():
    result = detect_country_hiring_eligibility(
        "This is a worldwide remote position.",
        country="India",
    )

    assert result == "hiring_country_unspecified"


def test_worldwide_remote_with_india_hiring_confirmation():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description=(
            "This is a worldwide remote position. "
            "We currently hire employees in India."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Eligible"


def test_worldwide_remote_with_india_hiring_exclusion():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description=(
            "This is a worldwide remote position. "
            "We do not hire employees in India."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


def test_asia_region_without_india_confirmation_is_uncertain():
    result = assess_job_eligibility(
        job_location="Asia",
        description="Remote position available across Asia.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_asia_region_with_india_hiring_confirmation():
    result = assess_job_eligibility(
        job_location="Asia",
        description=(
            "Remote position available across Asia. "
            "We currently hire employees in India."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Eligible"


def test_asia_region_with_india_hiring_exclusion():
    result = assess_job_eligibility(
        job_location="Asia",
        description=(
            "Remote position available across Asia. "
            "We do not hire employees in India."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


def test_us_only_without_sponsorship_is_ineligible():
    result = assess_job_eligibility(
        job_location="United States",
        description=(
            "Remote position restricted to the United States. "
            "Candidates must have US work authorization. "
            "We do not offer visa sponsorship."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


def test_us_only_with_sponsorship_is_uncertain():
    result = assess_job_eligibility(
        job_location="United States",
        description=(
            "Remote position restricted to the United States. "
            "Visa sponsorship available."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_us_job_with_explicit_india_hiring_and_remote_is_eligible():
    result = assess_job_eligibility(
        job_location="United States",
        description=(
            "Remote position. Candidates may work from India. "
            "We currently hire employees in India."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Eligible"


def test_india_onsite_job_is_uncertain():
    result = assess_job_eligibility(
        job_location="India",
        description="This is an onsite position based in India.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_india_hybrid_job_is_uncertain():
    result = assess_job_eligibility(
        job_location="India",
        description="This is a hybrid position based in India.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_india_location_without_work_arrangement_is_uncertain():
    result = assess_job_eligibility(
        job_location="India",
        description="Software Engineer position based in India.",
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"



def test_india_location_with_us_only_restriction():
    result = assess_job_eligibility(
        job_location="India",
        description=(
            "This position is remote but only available "
            "to candidates residing in the United States."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


def test_worldwide_location_with_us_only_restriction():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description=(
            "Remote position restricted to candidates "
            "residing in the United States."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


def test_detect_us_residence_restriction():
    result = detect_country_residence_restriction(
        "This position is remote but only available "
        "to candidates residing in the United States.",
        country="United States",
    )

    assert result == "residence_restriction_confirmed"


def test_worldwide_location_without_remote_or_india_confirmation_is_uncertain():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description=(
            "Our company operates in 195 countries "
            "and provides services to global customers."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"


def test_worldwide_location_with_india_hiring_but_no_remote_confirmation_is_uncertain():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description=(
            "We currently hire employees in India. "
            "Our company provides services globally."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Uncertain"




def test_canada_residence_restriction_without_sponsorship_is_ineligible():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description=(
            "Remote position. Candidates must reside in Canada. "
            "No visa sponsorship."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


def test_uk_residence_restriction_without_sponsorship_is_ineligible():
    result = assess_job_eligibility(
        job_location="Worldwide",
        description=(
            "Remote position. Candidates must be based in "
            "the United Kingdom. No visa sponsorship."
        ),
        authorized_countries=["India"],
    )

    assert result["status"] == "Ineligible"


from intelligence.location_eligibility_analyzer import resolve_location_country


# --------------------------------------------------
# Location Country Resolution Tests
# --------------------------------------------------

@pytest.mark.parametrize(
    "location, expected_country",
    [
        ("Hamburg", "germany"),
        ("Berlin", "germany"),
        ("Munich", "germany"),
        ("Paris", "france"),
        ("Lyon", "france"),
        ("London", "united kingdom"),
        ("Amsterdam", "netherlands"),
        ("Rotterdam", "netherlands"),
        ("Zürich", "switzerland"),
        ("Basel", "switzerland"),
        ("Hyderabad", "india"),
        ("London, Ireland", "ireland"),
        ("Paris, France", "france"),
        ("Amsterdam, Noord-Holland, Netherlands", "netherlands"),
    ],
)
def test_resolve_location_country(location, expected_country):
    assert resolve_location_country(location) == expected_country


def test_resolve_unknown_location():
    assert resolve_location_country("Unknown City") is None


def test_resolve_ambiguous_location():
    assert resolve_location_country("Freiburg-Basel") is None


# --------------------------------------------------
# Country Compatibility Tests
# --------------------------------------------------

@pytest.mark.parametrize(
    "location, expected",
    [
        ("Hamburg", "Incompatible"),
        ("Paris, France", "Incompatible"),
        ("Amsterdam", "Incompatible"),
        ("Zürich", "Incompatible"),
        ("Hyderabad", "Compatible"),
        ("London, Ireland", "Incompatible"),
        ("Unknown City", "Uncertain"),
        ("Freiburg-Basel", "Uncertain"),
    ],
)
def test_city_location_compatibility(location, expected):
    assert assess_location_compatibility(location, "India") == expected
