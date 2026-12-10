"""Tests for the MCP tools, called through the MCP server (fake session, no network)."""

from __future__ import annotations

import asyncio
import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from mcp_linkedin.api_client import LinkedInAPIClient
from mcp_linkedin.server import create_server
from mcp_linkedin.tools.posts import MAX_POST_CHARS

EXPECTED_TOOLS = {
    "linkedin_auth_status",
    "linkedin_get_userinfo",
    "linkedin_list_snapshot_domains",
    "linkedin_get_profile_snapshot",
    "linkedin_plan_profile_changes",
    "linkedin_create_post",
}
NO_DATA = {"message": "No data found for this memberId", "status": 404}


def _snapshot(domain: str, *records: dict) -> dict:
    return {"elements": [{"snapshotDomain": domain, "snapshotData": list(records)}]}


def test_all_tools_are_registered(server) -> None:
    tools = asyncio.run(server.list_tools())
    assert {tool.name for tool in tools} == EXPECTED_TOOLS


def test_auth_status_never_returns_tokens(server, call, config, session) -> None:
    status = call(server, "linkedin_auth_status")
    assert status["member_token"]["configured"] is True
    assert status["portability_token"]["configured"] is True
    assert "check" not in status["member_token"]
    dumped = json.dumps(status)
    assert config.access_token not in dumped
    assert config.portability_token not in dumped
    assert session.calls == []


def test_auth_status_verify_reports_valid_tokens(server, call, session) -> None:
    session.add(200, {"sub": "abc"})
    session.add(200, {"elements": [{"memberComplianceScopes": ["DMA"]}]})
    status = call(server, "linkedin_auth_status", {"verify": True})
    assert status["member_token"]["check"] == {"valid": True}
    assert status["portability_token"]["check"] == {"valid": True}


def test_auth_status_verify_detects_the_same_token_twice(config, session, call) -> None:
    config.portability_token = config.access_token
    server = create_server(config, client=LinkedInAPIClient(config, session=session))
    session.add(200, {"sub": "abc"})
    status = call(server, "linkedin_auth_status", {"verify": True})
    check = status["portability_token"]["check"]
    assert check["valid"] is False
    assert "same value" in check["error"]
    assert len(session.calls) == 1
    assert config.access_token not in json.dumps(status)


def test_auth_status_verify_explains_a_token_from_the_wrong_app(server, call, session) -> None:
    session.add(200, {"sub": "abc"})
    session.add(
        403,
        {"message": "Not enough permissions to access: partnerApiMemberComplianceAuthorizations"},
    )
    check = call(server, "linkedin_auth_status", {"verify": True})["portability_token"]["check"]
    assert check["valid"] is False
    assert "Member Data Portability (Member) Default Company" in check["error"]


def test_auth_status_verify_reports_missing_tokens(config, session, call) -> None:
    config.access_token = ""
    config.portability_token = ""
    server = create_server(config, client=LinkedInAPIClient(config, session=session))
    status = call(server, "linkedin_auth_status", {"verify": True})
    assert status["member_token"]["check"] == {
        "valid": False,
        "error": "LINKEDIN_ACCESS_TOKEN is not set",
    }
    assert status["portability_token"]["check"]["error"] == "LINKEDIN_PORTABILITY_TOKEN is not set"
    assert session.calls == []


def test_userinfo_redacts_the_email_by_default(server, call, session) -> None:
    session.add(
        200, {"sub": "abc", "name": "Lukas", "email": "l@example.com", "email_verified": True}
    )
    info = call(server, "linkedin_get_userinfo")
    assert info["person_urn"] == "urn:li:person:abc"
    assert info["email"] == "[REDACTED]"
    assert info["email_verified"] is True


def test_userinfo_with_private_data(server, call, session) -> None:
    session.add(200, {"sub": "abc", "email": "l@example.com"})
    assert (
        call(server, "linkedin_get_userinfo", {"include_private": True})["email"] == "l@example.com"
    )


def test_create_post_preview_sends_nothing(server, call, session) -> None:
    result = call(server, "linkedin_create_post", {"text": "Hello LinkedIn"})
    assert result["published"] is False
    content = result["preview"]["specificContent"]["com.linkedin.ugc.ShareContent"]
    assert content["shareCommentary"]["text"] == "Hello LinkedIn"
    assert content["shareMediaCategory"] == "NONE"
    assert session.calls == []


def test_create_post_article_preview(server, call) -> None:
    result = call(
        server,
        "linkedin_create_post",
        {
            "text": "Read this",
            "article_url": "https://opentree.cz",
            "article_title": "OpenTree",
            "visibility": "CONNECTIONS",
        },
    )
    preview = result["preview"]
    media = preview["specificContent"]["com.linkedin.ugc.ShareContent"]["media"][0]
    assert media == {
        "status": "READY",
        "originalUrl": "https://opentree.cz",
        "title": {"text": "OpenTree"},
    }
    assert preview["visibility"] == {"com.linkedin.ugc.MemberNetworkVisibility": "CONNECTIONS"}


def test_create_post_publishes_with_confirm(server, call, session) -> None:
    session.add(200, {"sub": "abc"})
    session.add(201, {}, headers={"X-RestLi-Id": "urn:li:share:42"})
    result = call(server, "linkedin_create_post", {"text": "Hello", "confirm": True})
    assert result == {
        "published": True,
        "post_urn": "urn:li:share:42",
        "url": "https://www.linkedin.com/feed/update/urn:li:share:42/",
    }
    assert session.calls[1]["json"]["author"] == "urn:li:person:abc"


def test_create_post_is_blocked_in_readonly_mode(config, session, call) -> None:
    config.readonly = True
    server = create_server(config, client=LinkedInAPIClient(config, session=session))
    with pytest.raises(ToolError, match="LINKEDIN_READONLY"):
        call(server, "linkedin_create_post", {"text": "Hello", "confirm": True})
    assert session.calls == []


@pytest.mark.parametrize(
    "arguments, message",
    [
        ({"text": "x" * (MAX_POST_CHARS + 1)}, "3000"),
        ({"text": "   "}, "empty"),
        ({"text": "Hi", "article_title": "T"}, "article_url"),
    ],
)
def test_create_post_validation(server, call, session, arguments, message) -> None:
    with pytest.raises(ToolError, match=message):
        call(server, "linkedin_create_post", arguments)
    assert session.calls == []


def test_snapshot_private_domain_requires_opt_in(server, call, session) -> None:
    with pytest.raises(ToolError, match="include_private"):
        call(server, "linkedin_get_profile_snapshot", {"domain": "INBOX"})
    assert session.calls == []


def test_snapshot_redacts_private_fields(server, call, session) -> None:
    session.add(200, _snapshot("PROFILE", {"Headline": "Engineer", "Zip Code": "11000"}))
    session.add(404, NO_DATA)
    result = call(server, "linkedin_get_profile_snapshot", {"domain": "profile"})
    assert result["domain"] == "PROFILE"
    assert result["records"] == [{"Headline": "Engineer", "Zip Code": "[REDACTED]"}]


def test_snapshot_without_data_has_a_note(server, call, session) -> None:
    session.add(404, NO_DATA)
    assert "note" in call(server, "linkedin_get_profile_snapshot", {"domain": "SKILLS"})


def test_snapshot_rejects_bad_max_pages(server, call) -> None:
    with pytest.raises(ToolError, match="max_pages"):
        call(server, "linkedin_get_profile_snapshot", {"max_pages": 0})


def test_list_snapshot_domains(server, call) -> None:
    domains = call(server, "linkedin_list_snapshot_domains")
    assert "PROFILE" in domains["profile"]
    assert "INBOX" in domains["private"]


def test_plan_requires_a_field(server, call) -> None:
    with pytest.raises(ToolError, match="at least one"):
        call(server, "linkedin_plan_profile_changes")


def test_plan_compares_with_the_live_profile(server, call, session) -> None:
    session.add(200, _snapshot("PROFILE", {"Headline": "Old", "Summary": "About"}))
    session.add(404, NO_DATA)
    session.add(200, _snapshot("SKILLS", {"Name": "Docker"}))
    session.add(404, NO_DATA)
    plan = call(
        server, "linkedin_plan_profile_changes", {"headline": "New", "skills": ["Docker", "Rust"]}
    )
    assert [change["action"] for change in plan["changes"]] == ["replace", "add"]
    assert [c["params"]["domain"] for c in session.calls] == [
        "PROFILE",
        "PROFILE",
        "SKILLS",
        "SKILLS",
    ]


def test_plan_fails_on_an_empty_profile_snapshot(server, call, session) -> None:
    session.add(404, NO_DATA)
    with pytest.raises(ToolError, match="PROFILE snapshot is empty"):
        call(server, "linkedin_plan_profile_changes", {"headline": "New"})
