"""Tests for the command-line entry point."""

from __future__ import annotations

import pytest

from mcp_linkedin import __version__
from mcp_linkedin.server import main


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_missing_env_file_is_reported(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--env-file", "/nonexistent/.env"])
    assert info.value.code == 2
    assert "env file not found" in capsys.readouterr().err


def test_invalid_config_is_reported(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Registering the variable with monkeypatch undoes the value load_dotenv sets.
    monkeypatch.setenv("LINKEDIN_READONLY", "false")
    env_file = tmp_path / ".env"
    env_file.write_text("LINKEDIN_READONLY=maybe\n")
    with pytest.raises(SystemExit) as info:
        main(["--env-file", str(env_file)])
    assert info.value.code == 2
    assert "LINKEDIN_READONLY" in capsys.readouterr().err
