from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, Optional


def _post_json(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: int = 20) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _openai_summary(prompt: str) -> Optional[str]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        out = _post_json(
            "https://api.openai.com/v1/chat/completions",
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            {
                "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content": "You are an incident response assistant."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            },
        )
        choices = out.get("choices", [])
        if not choices:
            return None
        return choices[0].get("message", {}).get("content")
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError):
        return None


def _gemini_summary(prompt: str) -> Optional[str]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None

    model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    try:
        out = _post_json(
            url,
            {"Content-Type": "application/json"},
            {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": (
                                    "You are an incident response assistant. "
                                    "Return one concise paragraph with top diagnosis and next action.\n\n"
                                    + prompt
                                )
                            }
                        ]
                    }
                ]
            },
        )
        candidates = out.get("candidates", [])
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts", [])
        if not parts:
            return None
        return parts[0].get("text")
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError):
        return None


def maybe_llm_summary(prompt: str) -> Optional[str]:
    provider = os.getenv("SIGNALDESK_PROVIDER", "").strip().lower()

    if provider == "openai":
        return _openai_summary(prompt)
    if provider == "gemini":
        return _gemini_summary(prompt)

    # Autoselect
    return _gemini_summary(prompt) or _openai_summary(prompt)
