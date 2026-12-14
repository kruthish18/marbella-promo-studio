"""Ask Gemini a question and get JSON back in a shape we define."""
import os
import time

from google import genai
from google.genai import errors, types

MODEL = "gemini-3.8-flash"  # free tier. Override with GEMINI_MODEL in .env


def has_key():
    return bool(os.getenv("GEMINI_API_KEY"))


def ask_json(contents, schema):
    """contents: text and image parts. schema: a pydantic model. Returns a dict."""
    if not has_key():
        raise SystemExit(
            "GEMINI_API_KEY is missing. Get a free key at https://aistudio.google.com/apikey "
            "and put it in .env (or use --script to skip Gemini)."
        )
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    config = types.GenerateContentConfig(
        response_mime_type="application/json", response_schema=schema)

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", MODEL), contents=contents, config=config)
            break
        except errors.APIError as error:  # the free tier is sometimes busy
            if error.code not in (429, 500, 503) or attempt == 2:
                raise SystemExit(f"Gemini request failed: {error}")
            print(f"  Gemini is busy ({error.code}), retrying...")
            time.sleep(20)

    if response.parsed is None:
        raise SystemExit(f"Gemini did not return usable JSON:\n{response.text}")
    return response.parsed.model_dump()
