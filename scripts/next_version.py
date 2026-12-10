#!/usr/bin/env python3
"""Compute the next release version from git tags and conventional commits.

The latest vX.Y.Z tag reachable from HEAD is the current version. With
``--bump auto`` the commits since that tag decide the bump:

- ``type!:`` header or ``BREAKING CHANGE:`` footer -> major (minor while the major is 0)
- ``feat:``                                       -> minor
- ``fix:`` or ``perf:``                           -> patch (Dependabot uses ``fix(deps):``)
- anything else (ci, docs, test, chore, ...)      -> no release

An explicit ``--bump patch|minor|major`` releases any new commits. Nothing is
released when HEAD has no commits since the latest tag.

Prints GitHub Actions outputs ``version``, ``previous`` and ``bump``;
``version`` is empty when there is nothing to release.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys

TAG_PATTERN = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
HEADER_PATTERN = re.compile(r"^(?P<type>[a-z]+)(?:\([^)]*\))?(?P<breaking>!)?: ")
BREAKING_FOOTER = re.compile(r"^BREAKING[ -]CHANGE: ", re.MULTILINE)
BUMPS = ("patch", "minor", "major")

Version = tuple[int, int, int]


def parse_tag(tag: str) -> Version | None:
    match = TAG_PATTERN.match(tag)
    if match is None:
        return None
    major, minor, patch = (int(part) for part in match.groups())
    return major, minor, patch


def latest_version(tags: list[str]) -> Version | None:
    versions = [version for version in map(parse_tag, tags) if version is not None]
    return max(versions) if versions else None


def bump_from_commits(messages: list[str]) -> str | None:
    """Return the highest bump implied by conventional commit messages."""
    level: str | None = None
    for message in messages:
        match = HEADER_PATTERN.match(message)
        if (match and match.group("breaking")) or BREAKING_FOOTER.search(message):
            return "major"
        if match and match.group("type") == "feat":
            level = "minor"
        elif match and match.group("type") in ("fix", "perf") and level is None:
            level = "patch"
    return level


def compute(tags: list[str], messages: list[str], requested: str) -> tuple[str, str, str]:
    """Return ``(version, previous, bump)``; version is empty when nothing is released."""
    current = latest_version(tags)
    previous = "" if current is None else "{}.{}.{}".format(*current)
    if not messages:
        return "", previous, "none"
    major, minor, patch = current or (0, 0, 0)
    if requested == "auto":
        bump = bump_from_commits(messages)
        if bump is None:
            return "", previous, "none"
        if bump == "major" and major == 0:
            bump = "minor"
    else:
        bump = requested
    if bump == "major":
        major, minor, patch = major + 1, 0, 0
    elif bump == "minor":
        minor, patch = minor + 1, 0
    else:
        patch += 1
    return f"{major}.{minor}.{patch}", previous, bump


def _git(*args: str) -> str:
    result = subprocess.run(["git", *args], check=True, capture_output=True, text=True)
    return result.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute the next release version.")
    parser.add_argument("--bump", choices=("auto", *BUMPS), default="auto")
    args = parser.parse_args(argv)

    tags = _git("tag", "--merged", "HEAD", "--list", "v*").split()
    current = latest_version(tags)
    revisions = "v{}.{}.{}..HEAD".format(*current) if current else "HEAD"
    log = _git("log", "--format=%B%x00", revisions)
    messages = [message.strip() for message in log.split("\x00") if message.strip()]

    version, previous, bump = compute(tags, messages, args.bump)
    print(f"version={version}")
    print(f"previous={previous}")
    print(f"bump={bump}")
    summary = f"v{version} ({bump})" if version else "nothing to release"
    print(f"{len(messages)} commit(s) since {previous or 'the start'}: {summary}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
