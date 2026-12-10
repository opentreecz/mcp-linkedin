"""Tests for configuration loading."""

from __future__ import annotations

import pytest

from mcp_linkedin.config import DEFAULT_API_BASE_URL, Config

ENV_KEYS = (
    "LINKEDIN_ACCESS_TOKEN",
    "LINKEDIN_PORTABILITY_TOKEN",
    "LINKEDIN_API_BASE_URL",
    "LINKEDIN_TIMEOUT",
    "LINKEDIN_READONLY",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_defaults() -> None:
    config = Config.from_env()
    assert config.access_token == ""
    assert config.portability_token == ""
    assert config.api_base_url == DEFAULT_API_BASE_URL
    assert config.timeout == 30.0
    assert config.readonly is False


def test_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LINKEDIN_ACCESS_TOKEN", " member ")
    monkeypatch.setenv("LINKEDIN_PORTABILITY_TOKEN", "dma")
    monkeypatch.setenv("LINKEDIN_API_BASE_URL", "https://mock.local/")
    monkeypatch.setenv("LINKEDIN_TIMEOUT", "12.5")
    monkeypatch.setenv("LINKEDIN_READONLY", "Yes")
    config = Config.from_env()
    assert config.access_token == "member"
    assert config.portability_token == "dma"
    assert config.api_base_url == "https://mock.local"
    assert config.timeout == 12.5
    assert config.readonly is True


@pytest.mark.parametrize("value", ["ture", "2", "enabled"])
def test_invalid_readonly_raises(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("LINKEDIN_READONLY", value)
    with pytest.raises(ValueError, match="LINKEDIN_READONLY"):
        Config.from_env()


@pytest.mark.parametrize("value", ["abc", "0", "-5"])
def test_invalid_timeout_raises(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("LINKEDIN_TIMEOUT", value)
    with pytest.raises(ValueError, match="LINKEDIN_TIMEOUT"):
        Config.from_env()


def test_repr_hides_tokens() -> None:
    config = Config(access_token="secret-a", portability_token="secret-b")
    assert "secret-a" not in repr(config)
    assert "secret-b" not in repr(config)
