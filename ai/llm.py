"""Talks to a real LLM (Google Gemini) over its REST API.

No API key? Every function returns None and the app uses simple offline rules.
So the demo never breaks, even without internet at the hackathon.
"""
import time
import json
import logging
import os

import requests

log = logging.getLogger("llm")
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def api_key():
    return os.environ.get("GEMINI_API_KEY", "").strip()


def model_name():
    return os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")


def embed_model():
    return os.environ.get("GEMINI_EMBED_MODEL", "gemini-embedding-001")


def enabled():
    return bool(api_key())



def _post(url, body):
    headers = {"x-goog-api-key": api_key()}
    retryable_codes = {408, 429, 500, 502, 503, 504}

    for attempt in range(3):
        try:
            response = requests.post(
                url,
                json=body,
                timeout=(10, 35),
                headers=headers
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException as error:
            status = getattr(
                getattr(error, "response", None),
                "status_code", None
            )

            retryable = (
                status in retryable_codes
                or isinstance(
                    error,
                    (requests.Timeout, requests.ConnectionError)
                )
            )

            if not retryable or attempt == 2:
                raise

            wait = 2 ** attempt
            log.warning(
                "Gemini request failed. Retrying in %s seconds: %s",
                wait, error
            )
            time.sleep(wait)



def ask(prompt, as_json=False):
    """Send a prompt, get text back (or a dict if as_json). None on any failure."""
    if not enabled():
        return None
    body = {"contents": [{"parts": [{"text": prompt}]}]}
    if as_json:
        body["generationConfig"] = {"responseMimeType": "application/json"}
    try:
        data = _post(f"{BASE_URL}/{model_name()}:generateContent", body)
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
        if not as_json:
            return text or None
        result = json.loads(text)
        return result if isinstance(result, dict) else None
    except Exception as error:  # network, quota, bad model name, bad JSON
        log.warning("LLM call failed, using offline logic: %s", error)
        return None


def embed(texts):
    """Turn texts into vectors (embeddings). None on any failure."""
    if not enabled():
        return None
    model = f"models/{embed_model()}"
    body = {"requests": [{"model": model, "content": {"parts": [{"text": t}]}} for t in texts]}
    try:
        data = _post(f"{BASE_URL}/{embed_model()}:batchEmbedContents", body)
        return [e["values"] for e in data["embeddings"]]
    except Exception as error:
        log.warning("Embedding call failed, using TF-IDF: %s", error)
        return None
