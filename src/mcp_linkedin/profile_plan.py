"""Change plans for profile sections that LinkedIn's API cannot edit.

The Profile Edit API needs the partner-only ``w_compliance`` permission, so the
server compares the desired values with the live profile (Member Snapshot data)
and lists the edits for the member to apply on linkedin.com.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

# LinkedIn UI limits.
HEADLINE_MAX_CHARS = 220
SUMMARY_MAX_CHARS = 2600
SKILLS_MAX_COUNT = 100

APPLY_NOTE = (
    "Apply these changes manually on linkedin.com; LinkedIn's API cannot edit profile "
    "sections. Then call linkedin_plan_profile_changes again with the same values: an "
    "empty 'changes' list confirms the profile matches."
)


def current_profile(profile_records: Sequence[Any], skill_records: Sequence[Any]) -> dict[str, Any]:
    """Extract comparable values from PROFILE and SKILLS snapshot records."""
    first = profile_records[0] if profile_records and isinstance(profile_records[0], dict) else {}
    return {
        "headline": first.get("Headline") or "",
        "summary": first.get("Summary") or "",
        "skills": [name for name in (_skill_name(record) for record in skill_records) if name],
    }


def plan_profile_changes(
    current: dict[str, Any],
    headline: str | None = None,
    summary: str | None = None,
    skills: Sequence[str] | None = None,
) -> dict[str, Any]:
    """List the edits that turn ``current`` into the desired values.

    Only arguments that are not None are compared. Skills are compared
    case-insensitively; their order on the profile has to be set by hand.
    """
    changes: list[dict[str, Any]] = []
    warnings: list[str] = []

    for field, section, desired, limit in (
        ("headline", "Intro > Headline", headline, HEADLINE_MAX_CHARS),
        ("summary", "About", summary, SUMMARY_MAX_CHARS),
    ):
        if desired is None:
            continue
        new_value = _normalize_text(desired)
        if len(new_value) > limit:
            warnings.append(f"{field} has {len(new_value)} characters; LinkedIn allows {limit}.")
        old_value = _normalize_text(current.get(field) or "")
        if new_value != old_value:
            changes.append(
                {
                    "section": section,
                    "field": field,
                    "action": "replace",
                    "current": old_value,
                    "new": new_value,
                }
            )

    if skills is not None:
        wanted = _unique(skills)
        on_profile = _unique(current.get("skills") or [])
        if len(wanted) > SKILLS_MAX_COUNT:
            warnings.append(f"{len(wanted)} skills requested; LinkedIn allows {SKILLS_MAX_COUNT}.")
        present = {skill.casefold() for skill in on_profile}
        requested = {skill.casefold() for skill in wanted}
        missing = [skill for skill in wanted if skill.casefold() not in present]
        unlisted = [skill for skill in on_profile if skill.casefold() not in requested]
        if missing:
            changes.append(
                {"section": "Skills", "field": "skills", "action": "add", "values": missing}
            )
        if unlisted:
            changes.append(
                {
                    "section": "Skills",
                    "field": "skills",
                    "action": "review",
                    "values": unlisted,
                    "note": "On the profile but not requested; remove them if they no longer apply.",
                }
            )

    return {"changes": changes, "warnings": warnings, "apply": APPLY_NOTE}


def _normalize_text(value: str) -> str:
    return str(value).replace("\r\n", "\n").strip()


def _skill_name(record: Any) -> str:
    if isinstance(record, dict):
        return str(record.get("Name") or "").strip()
    return str(record).strip()


def _unique(values: Iterable[str]) -> list[str]:
    """Strip, drop empty values and remove case-insensitive duplicates, keeping order."""
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        cleaned = str(value).strip()
        key = cleaned.casefold()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result
