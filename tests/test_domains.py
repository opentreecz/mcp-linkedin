"""Tests for Member Snapshot domain handling."""

from __future__ import annotations

import pytest

from mcp_linkedin.domains import PRIVATE_DOMAINS, PROFILE_DOMAINS, resolve_domain


def test_domain_sets_cover_the_documented_list() -> None:
    assert PROFILE_DOMAINS.isdisjoint(PRIVATE_DOMAINS)
    assert len(PROFILE_DOMAINS) + len(PRIVATE_DOMAINS) == 66


def test_profile_domain_is_normalized() -> None:
    assert resolve_domain(" skills ", include_private=False) == "SKILLS"


def test_private_domain_requires_opt_in() -> None:
    with pytest.raises(PermissionError, match="include_private"):
        resolve_domain("INBOX", include_private=False)
    assert resolve_domain("INBOX", include_private=True) == "INBOX"


def test_unknown_domain_is_treated_as_private() -> None:
    with pytest.raises(PermissionError):
        resolve_domain("NEW_DOMAIN", include_private=False)


@pytest.mark.parametrize("value", ["", "PROFILE;DROP", "1PROFILE", "PRO FILE"])
def test_invalid_domain_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        resolve_domain(value, include_private=True)
