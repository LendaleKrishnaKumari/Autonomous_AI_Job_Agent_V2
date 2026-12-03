
from intelligence.location_eligibility_analyzer import assess_job_eligibility

cases = [
    (
        "Canada Only, no sponsorship",
        "Canada Only",
        "Remote position restricted to Canada. We do not offer visa sponsorship.",
    ),
    (
        "Canada residence restriction",
        "Worldwide",
        "Remote position. Candidates must reside in Canada. No visa sponsorship.",
    ),
    (
        "Canada authorization restriction",
        "Canada Only",
        "Candidates must have Canada work authorization. No visa sponsorship.",
    ),
    (
        "UK residence restriction",
        "Worldwide",
        "Remote position. Candidates must be based in the United Kingdom. No visa sponsorship.",
    ),
    (
        "US location without sponsorship details",
        "US Only",
        "Software Engineer position.",
    ),
    (
        "Canada location without sponsorship details",
        "Canada Only",
        "Software Engineer position.",
    ),
]

print("\n========== COUNTRY ELIGIBILITY DIAGNOSTICS ==========\n")

for name, location, description in cases:
    result = assess_job_eligibility(
        job_location=location,
        description=description,
        authorized_countries=["India"],
    )

    print(f"Scenario: {name}")
    print(f"Location: {location}")
    print(f"Status: {result['status']}")
    print(f"Reason: {result['reason']}")
    print("-" * 65)
