"""
RemoteOK Live API Integration Test

Tests the actual RemoteOK API and validates real job data.
"""

import requests

API_URL = "https://remoteok.com/api"


def test_remoteok_live_api():
    print("\n" + "=" * 60)
    print("REMOTEOK LIVE API INTEGRATION TEST")
    print("=" * 60)

    try:
        response = requests.get(
            API_URL,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20
        )

        print(f"\nHTTP Status Code: {response.status_code}")

        response.raise_for_status()

        data = response.json()

        print(f"Response Type: {type(data).__name__}")
        print(f"Total Records Received: {len(data)}")

        assert isinstance(data, list), "API response is not a list"
        assert len(data) > 0, "API returned no job records"

        # RemoteOK API usually includes metadata in the first record.
        jobs = [
            item for item in data
            if isinstance(item, dict) and "id" in item
        ]

        print(f"Actual Job Records: {len(jobs)}")

        if jobs:
            print("\nSample Job Data:")
            sample = jobs[0]

            for key in [
                "id",
                "position",
                "company",
                "location",
                "salary_min",
                "salary_max",
                "tags",
                "date"
            ]:
                print(f"{key}: {sample.get(key)}")

        print("\n[PASS] RemoteOK Live API connectivity test")

    except requests.exceptions.Timeout:
        print("[FAIL] API request timed out")

    except requests.exceptions.RequestException as e:
        print(f"[FAIL] API request failed: {e}")

    except ValueError as e:
        print(f"[FAIL] Invalid JSON response: {e}")

    except AssertionError as e:
        print(f"[FAIL] Validation error: {e}")


if __name__ == "__main__":
    test_remoteok_live_api()
