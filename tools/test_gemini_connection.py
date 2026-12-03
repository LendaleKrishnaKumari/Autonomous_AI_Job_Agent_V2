
import json
import logging

from google import genai

from config import settings
from scoring.llm_job_scorer import _request_gemini


def main():
    if not settings.GEMINI_API_KEY:
        print("[FAIL] GEMINI_API_KEY is not configured.")
        return

    client = None

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        result = _request_gemini(
            client,
            'Return JSON only: {"status": "connected", "score": 8}',
        )

        if result.get("status") == "connected":
            print("[SUCCESS] Gemini API connection established.")
            print("Model:", settings.GEMINI_MODEL)
            print("Response:", json.dumps(result))
        else:
            print("[WARNING] Gemini responded, but unexpected JSON was returned.")
            print(json.dumps(result))

    except Exception as error:
        print("[FAIL] Gemini API request failed after retry handling.")
        print("Error type:", type(error).__name__)
        print("Error:", str(error))

    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
