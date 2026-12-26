"""Secret redaction for logs and step output."""

from __future__ import annotations

import re

_PATTERNS = [
    # key=value / key: value assignments
    (re.compile(r"(?i)\b(api[_-]?key|token|secret|password|passwd|authorization)\b\s*[:=]\s*\S+"),
     r"\1=***REDACTED***"),
    # Bearer tokens
    (re.compile(r"(?i)\bBearer\s+\S+"), "Bearer ***REDACTED***"),
    # OpenAI-style keys and GitHub tokens
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"), "***REDACTED***"),
    (re.compile(r"\bgh[posur]_[A-Za-z0-9]{8,}"), "***REDACTED***"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{8,}"), "***REDACTED***"),
]


def redact(text: str) -> str:
    """Replace likely secrets in *text* with ``***REDACTED***``."""
    if not text:
        return text
    out = text
    for pattern, replacement in _PATTERNS:
        out = pattern.sub(replacement, out)
    return out
