"""Google Gemini (free tier) over plain REST."""
import json
import re
import time

import requests

from . import config

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


# --- tiny helpers for Gemini's response schema format ---
def s_str(enum=None):
    return {"type": "STRING", **({"enum": list(enum)} if enum else {})}


def s_int():
    return {"type": "INTEGER"}


def s_bool():
    return {"type": "BOOLEAN"}


def s_arr(items):
    return {"type": "ARRAY", "items": items}


def s_obj(**props):
    return {"type": "OBJECT", "properties": props, "required": list(props), "propertyOrdering": list(props)}


class LLMError(RuntimeError):
    pass


def _call(model: str, body: dict) -> dict:
    key = config.get("GEMINI_API_KEY")
    for attempt in range(4):
        try:
            resp = requests.post(URL.format(model=model), json=body, timeout=300,
                                 headers={"x-goog-api-key": key})
        except requests.RequestException as exc:  # timeout or dropped connection
            if attempt == 3:
                raise LLMError(f"{model}: {exc}") from exc
            print(f"[llm] {model}: {type(exc).__name__}, retrying", flush=True)
            time.sleep(20 * (attempt + 1))
            continue
        if resp.status_code in (429, 500, 503) and attempt < 3:
            wait = 20 * (attempt + 1)
            print(f"[llm] {model}: HTTP {resp.status_code}, retrying in {wait}s", flush=True)
            time.sleep(wait)
            continue
        if resp.status_code != 200:
            raise LLMError(f"{model}: HTTP {resp.status_code}: {resp.text[:500]}")
        return resp.json()
    raise LLMError(f"{model}: still rate-limited")


def _generate(system: str, user: str, generation_config: dict, search: bool = False) -> str:
    body = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 32768, **generation_config},
    }
    if search:  # Google Search grounding (free tier, limited requests per day)
        body["tools"] = [{"google_search": {}}]
    errors = []
    for model in config.GEMINI_MODELS:
        try:
            data = _call(model, body)
        except LLMError as exc:
            errors.append(str(exc))
            continue
        candidates = data.get("candidates") or []
        if not candidates:
            errors.append(f"{model}: no candidates ({data.get('promptFeedback')})")
            continue
        cand = candidates[0]
        if cand.get("finishReason") not in (None, "STOP"):
            errors.append(f"{model}: finishReason={cand.get('finishReason')}")
            continue
        text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
        print(f"[llm] {model}: {len(text)} chars", flush=True)
        return text
    raise LLMError("All Gemini models failed:\n" + "\n".join(errors))


def generate_json(system: str, user: str, schema: dict) -> dict:
    text = _generate(system, user, {"responseMimeType": "application/json", "responseSchema": schema})
    text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMError(f"Model returned invalid JSON: {exc}\n{text[:500]}") from exc


def generate_text(system: str, user: str, search: bool = False) -> str:
    """Plain text answer. With search=True Gemini may look things up on Google first; if that
    fails on every model, it answers again without search."""
    if search:
        try:
            return _generate(system, user, {"temperature": 0.3}, search=True)
        except LLMError as exc:
            print(f"[llm] search grounding failed, retrying without it: {str(exc)[:300]}", flush=True)
    return _generate(system, user, {"temperature": 0.5})
