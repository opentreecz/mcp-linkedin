"""Redaction of secrets and private data before results reach the model."""

from __future__ import annotations

from typing import Any, Iterable

REDACTED = "[REDACTED]"

# Case-insensitive substrings of keys whose values are private. Keys follow
# LinkedIn's export column names, e.g. "Email Address", "Zip Code", "Birth Date".
PRIVATE_KEY_PARTS = (
    "email",
    "phone",
    "address",
    "birth",
    "zip",
    "instant messenger",
    "user agent",
)


def is_private_key(key: str) -> bool:
    """Return True when a dictionary key names private data."""
    lowered = key.lower()
    return any(part in lowered for part in PRIVATE_KEY_PARTS)


def redact_private(data: Any) -> Any:
    """Return a copy of ``data`` with non-empty values under private keys masked.

    Booleans and numbers are kept (e.g. ``email_verified``); only strings and
    containers can carry the private value itself.
    """
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if isinstance(key, str) and is_private_key(key) and _has_content(value):
                result[key] = REDACTED
            else:
                result[key] = redact_private(value)
        return result
    if isinstance(data, list):
        return [redact_private(item) for item in data]
    return data


def scrub_secrets(text: str, secrets: Iterable[str]) -> str:
    """Replace every occurrence of a known secret value in ``text``."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, REDACTED)
    return text


def _has_content(value: Any) -> bool:
    return isinstance(value, (str, list, dict)) and len(value) > 0
