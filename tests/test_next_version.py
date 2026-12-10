"""Tests for scripts/next_version.py."""

from __future__ import annotations

import subprocess

import pytest

from scripts.next_version import bump_from_commits, compute, latest_version, main


def test_latest_version_ignores_other_tags() -> None:
    assert latest_version(["v0.1.0", "v0.10.0", "v0.9.3", "latest", "v1.0"]) == (0, 10, 0)
    assert latest_version([]) is None


@pytest.mark.parametrize(
    "messages, expected",
    [
        (["fix(deps): bump requests from 2.34.2 to 2.35.0 (#3)"], "patch"),
        (["perf: cache the person URN"], "patch"),
        (["feat: add linkedin_delete_post", "fix: typo"], "minor"),
        (["feat(api)!: drop ugcPosts"], "major"),
        (["refactor: split the client\n\nBREAKING CHANGE: new config names"], "major"),
        (["ci(deps): bump actions/checkout", "docs: update README", "Initial commit"], None),
    ],
)
def test_bump_from_commits(messages: list[str], expected: str | None) -> None:
    assert bump_from_commits(messages) == expected


def test_first_release_from_a_feature() -> None:
    assert compute([], ["feat: initial scaffold", "Initial commit"], "auto") == (
        "0.1.0",
        "",
        "minor",
    )


def test_breaking_change_bumps_minor_before_1_0() -> None:
    assert compute(["v0.3.2"], ["feat!: rename tools"], "auto") == ("0.4.0", "0.3.2", "minor")


def test_breaking_change_bumps_major_after_1_0() -> None:
    assert compute(["v1.2.3"], ["feat!: rename tools"], "auto") == ("2.0.0", "1.2.3", "major")


def test_dependency_fix_is_a_patch_release() -> None:
    assert compute(["v0.1.0"], ["fix(deps): bump mcp"], "auto") == ("0.1.1", "0.1.0", "patch")


def test_ci_only_changes_are_not_released() -> None:
    assert compute(["v0.1.0"], ["ci(deps): bump actions"], "auto") == ("", "0.1.0", "none")


def test_nothing_is_released_without_new_commits() -> None:
    assert compute(["v0.1.0"], [], "patch") == ("", "0.1.0", "none")


def test_explicit_bump_overrides_the_commits() -> None:
    assert compute(["v0.1.0"], ["docs: readme"], "major") == ("1.0.0", "0.1.0", "major")


def _git(repo, *args: str) -> None:
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
    )


def test_main_reads_the_git_history(tmp_path, monkeypatch, capsys) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "feat: first")
    _git(tmp_path, "tag", "v0.1.0")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "fix: bug\n\nlonger body")
    monkeypatch.chdir(tmp_path)
    assert main(["--bump", "auto"]) == 0
    assert capsys.readouterr().out.splitlines() == ["version=0.1.1", "previous=0.1.0", "bump=patch"]
