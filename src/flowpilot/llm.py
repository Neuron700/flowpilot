"""Minimal OpenAI-compatible chat client (standard library only)."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Callable

DEFAULT_ENDPOINT = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4o-mini"
Transport = Callable[[str, bytes, dict], bytes]


def api_key() -> str | None:
    return os.environ.get("FLOWPILOT_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")


def build_payload(prompt: str, model: str = DEFAULT_MODEL,
                  system: str = "You are a concise automation assistant.") -> bytes:
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    return json.dumps(body).encode("utf-8")


def _urllib_transport(url: str, data: bytes, headers: dict) -> bytes:
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - user-configured endpoint
        return resp.read()


def parse_content(raw: bytes) -> str:
    data = json.loads(raw.decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def complete(prompt: str, model: str = DEFAULT_MODEL,
             endpoint: str = DEFAULT_ENDPOINT,
             transport: Transport | None = None) -> str:
    """Return the model's reply. Raises RuntimeError without an API key."""
    key = api_key()
    if not key:
        raise RuntimeError("no API key configured (FLOWPILOT_LLM_API_KEY)")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    raw = (transport or _urllib_transport)(endpoint, build_payload(prompt, model), headers)
    return parse_content(raw)
