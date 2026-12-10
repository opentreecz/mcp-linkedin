"""Tests for profile change plans."""

from __future__ import annotations

from mcp_linkedin.profile_plan import HEADLINE_MAX_CHARS, current_profile, plan_profile_changes

CURRENT = {
    "headline": "DevOps Engineer",
    "summary": "Line one\r\nLine two",
    "skills": ["Kubernetes", "Docker", "Ansible"],
}


def test_no_changes_when_values_match() -> None:
    plan = plan_profile_changes(
        CURRENT,
        headline=" DevOps Engineer ",
        summary="Line one\nLine two",
        skills=["kubernetes", "DOCKER", "Ansible"],
    )
    assert plan["changes"] == []
    assert plan["warnings"] == []


def test_headline_replacement_with_limit_warning() -> None:
    long_headline = "x" * (HEADLINE_MAX_CHARS + 1)
    plan = plan_profile_changes(CURRENT, headline=long_headline)
    assert plan["changes"] == [
        {
            "section": "Intro > Headline",
            "field": "headline",
            "action": "replace",
            "current": "DevOps Engineer",
            "new": long_headline,
        }
    ]
    assert "221 characters" in plan["warnings"][0]


def test_skills_to_add_and_review() -> None:
    plan = plan_profile_changes(CURRENT, skills=["Kubernetes", "Terraform", "terraform", " "])
    add, review = plan["changes"]
    assert add == {"section": "Skills", "field": "skills", "action": "add", "values": ["Terraform"]}
    assert review["action"] == "review"
    assert review["values"] == ["Docker", "Ansible"]


def test_only_requested_fields_are_compared() -> None:
    assert plan_profile_changes(CURRENT, summary="Line one\nLine two")["changes"] == []


def test_current_profile_from_snapshot_records() -> None:
    current = current_profile(
        [{"Headline": "H", "Summary": "S", "First Name": "L"}],
        [{"Name": "Rust"}, {"Name": ""}, "Python"],
    )
    assert current == {"headline": "H", "summary": "S", "skills": ["Rust", "Python"]}


def test_current_profile_without_records() -> None:
    assert current_profile([], []) == {"headline": "", "summary": "", "skills": []}
