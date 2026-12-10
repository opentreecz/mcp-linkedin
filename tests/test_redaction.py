"""Tests for secret scrubbing and private-data redaction."""

from __future__ import annotations

from mcp_linkedin.redaction import REDACTED, redact_private, scrub_secrets


def test_redacts_private_keys_recursively() -> None:
    data = {
        "Headline": "Platform Engineer",
        "Email Address": "me@example.com",
        "Zip Code": "11000",
        "Birth Date": "Jan 1",
        "nested": [{"Phone Numbers": "+420 123"}],
        "email_verified": True,
        "Address": "",
    }
    result = redact_private(data)
    assert result["Headline"] == "Platform Engineer"
    assert result["Email Address"] == REDACTED
    assert result["Zip Code"] == REDACTED
    assert result["Birth Date"] == REDACTED
    assert result["nested"][0]["Phone Numbers"] == REDACTED
    assert result["email_verified"] is True
    assert result["Address"] == ""
    assert data["Email Address"] == "me@example.com"


def test_scrub_secrets_replaces_known_values_and_ignores_empty() -> None:
    assert scrub_secrets("token abc and abc", ["abc", ""]) == f"token {REDACTED} and {REDACTED}"
