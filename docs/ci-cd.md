# CI/CD and automated releases

GitHub Actions is the main build procedure of this repository: every change is linted,
tested, built and composed there, and releases are produced only there.

## Pipeline

```text
pull request · push to main · manual run
                    │
          ┌─────────┴─────────┐
        lint                test        Python 3.10 / 3.13 / 3.15 (+ 3.10 with minimum deps)
          └─────────┬─────────┘
          ┌─────────┴─────────┐
        build              compose      sdist + wheel + smoke test │ image + HTTP smoke test
          └─────────┬─────────┘
   Dependabot PR, patch/minor ──► squash merge ──► Release workflow
```

## Workflows

| Workflow | Trigger | Does |
|---|---|---|
| `ci.yml` | Push to `main`, pull requests, manual | Runs the four stages; merges passing Dependabot updates and starts a release |
| `lint.yml` | Called, manual | `ruff check`, `ruff format --check`, actionlint, hadolint |
| `test.yml` | Called, manual | pytest with the 90 % coverage gate on Python 3.10, 3.13 and 3.15 with pinned dependencies, plus 3.10 with the minimum supported versions; `pip check` |
| `build.yml` | Called, manual | `compileall`, sdist + wheel (`python -m build`), `twine check --strict`, the wheel installed in a clean venv and smoke-tested over stdio |
| `compose.yml` | Called, manual | `docker compose config`, `build`, `up --wait`, smoke test over streamable HTTP, logs, `down` |
| `release.yml` | Manual, or started by `ci.yml` after a Dependabot merge | Computes the version, re-runs lint, test, compose and build on that commit, pushes the image, creates the tag and GitHub release |

## Dependabot

`.github/dependabot.yml` checks every Monday at 06:00 Europe/Prague:

| Ecosystem | Updates | Commit prefix | Released |
|---|---|---|---|
| pip | Pins in `requirements*.txt`; ranges in `pyproject.toml` only when a new version falls outside them | `fix(deps)`; dev tools `chore(deps-dev)` | Runtime updates: patch release |
| docker | `python` base image tag and digest in `Dockerfile` | `fix(deps)` | Patch release |
| github-actions | Pinned action SHAs | `ci(deps)` | No release |

Dependabot proposes a version only 3 days after it was published (its default cooldown);
security updates are not delayed.

## Automatic merge

The `dependabot` job in `ci.yml` runs only on Dependabot pull requests, and only after
lint, test, build and compose all passed in the same run. It:

1. reads the update type with `dependabot/fetch-metadata`;
2. squash-merges patch and minor updates (`--match-head-commit` merges exactly the tested
   commit);
3. starts `release.yml`, because a merge made with `GITHUB_TOKEN` triggers no push
   workflows (`workflow_dispatch` is the documented exception);
4. leaves major updates open with a notice, for review.

To merge major updates automatically as well, remove the `update-type` conditions from
the merge and release steps.

## Versioning and releases

The version comes from git tags (setuptools-scm); nothing is committed back to `main`.
`scripts/next_version.py` derives the next version from the Conventional Commits since
the latest `vX.Y.Z` tag:

| Commits since the last tag | Bump |
|---|---|
| `type!:` header or `BREAKING CHANGE:` footer | major (minor while the version is 0.x) |
| `feat:` | minor |
| `fix:`, `perf:` (including `fix(deps):`) | patch |
| Only `ci`, `chore`, `docs`, `test`, `refactor`, … | no release |

A release publishes, in this order:

1. `ghcr.io/opentreecz/mcp-linkedin:X.Y.Z`, `:X.Y` and `:latest` for linux/amd64 and
   linux/arm64, with SBOM and provenance attestations;
2. the tag `vX.Y.Z`, pushed with git;
3. a GitHub release with generated notes, the wheel and the sdist.

GitHub's Releases API cannot create tags in SHA-256 repositories during their preview
(HTTP 500), so step 2 pushes the tag with git; creating the release for that tag works
(v0.1.0). Should the API still answer HTTP 500, the workflow downgrades exactly that error
to a warning and keeps the wheel and sdist as the run's `dist` artifact. Any release can
also be installed from its tag:

```bash
pip install "git+ssh://git@github.com/opentreecz/mcp-linkedin.git@vX.Y.Z"
```

The image is pushed before the tag, so a failed run leaves no tag behind; re-run it.

Manual release: **Actions → Release → Run workflow**, with `auto` or a forced `patch`,
`minor` or `major`. Start the first release (`v0.1.0`) this way.

## One-time GitHub settings

- [ ] **Settings → General → Pull Requests:** enable *Automatically delete head branches*
      (removes merged Dependabot branches).
- [ ] **Settings → Advanced Security:** enable *Dependabot alerts* and *Dependabot
      security updates*; security pull requests go through the same checks and merge.
- [ ] **Settings → Actions → General:** allow GitHub Actions (at least `actions/*`,
      `docker/*` and `dependabot/*`). The workflows request their own `GITHUB_TOKEN`
      permissions, so the default read-only token setting is fine.
- [ ] After the first release, **Packages → mcp-linkedin → Package settings:** set the
      visibility to *Public* if the image should be pullable without logging in.
- [ ] Optional: a ruleset for `main` that requires the CI checks. Do not require pull
      request reviews, or the automatic merge cannot complete.

## SHA-256 repository

This repository uses git's SHA-256 object format (GitHub public preview since 2026-12-03).
Verified on 2026-12-10:

| Feature | Status |
|---|---|
| `actions/checkout` v7, git push/pull, tags pushed with git | Works |
| Dependabot version updates and pull requests | Works |
| GHCR image push (`context: .` instead of BuildKit's git context) | Works |
| Releases API creating the tag (`target_commitish`) | HTTP 500 |
| Releases API for a tag pushed with git | Works (v0.1.0); one earlier probe also returned HTTP 500 |

Report preview bugs in GitHub's SHA-256 repositories community discussion.

## Local equivalents

```bash
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/pytest --cov=mcp_linkedin
.venv/bin/python -m build && .venv/bin/twine check --strict dist/*
.venv/bin/python scripts/smoke.py --stdio .venv/bin/mcp-linkedin
cp -n .env.example .env
docker compose up -d --build --wait && .venv/bin/python scripts/smoke.py --url http://127.0.0.1:8000/mcp
docker compose down
```
