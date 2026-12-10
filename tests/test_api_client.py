"""Tests for the LinkedIn HTTP client (fake session, no network)."""

from __future__ import annotations

import pytest
import requests

from mcp_linkedin.api_client import SNAPSHOT_API_VERSION, LinkedInAPIClient, LinkedInAPIError

NO_DATA = {"message": "No data found for this memberId", "status": 404}


def _page(*records: dict) -> dict:
    return {"elements": [{"snapshotDomain": "SKILLS", "snapshotData": list(records)}]}


def test_userinfo_uses_the_member_token(client, session) -> None:
    session.add(200, {"sub": "abc", "name": "Lukas"})
    assert client.get_userinfo() == {"sub": "abc", "name": "Lukas"}
    call = session.calls[0]
    assert call["method"] == "GET"
    assert call["url"] == "https://api.test/v2/userinfo"
    assert call["headers"]["Authorization"] == f"Bearer {client.config.access_token}"
    assert call["timeout"] == 5.0


def test_missing_token_names_the_env_var(config, session) -> None:
    config.access_token = ""
    client = LinkedInAPIClient(config, session=session)
    with pytest.raises(LinkedInAPIError, match="LINKEDIN_ACCESS_TOKEN is not set"):
        client.get_userinfo()
    assert session.calls == []


def test_http_error_has_a_hint_and_no_token(client, session) -> None:
    token = client.config.access_token
    session.add(401, {"message": f"Invalid access token {token}", "status": 401})
    with pytest.raises(LinkedInAPIError) as info:
        client.get_userinfo()
    message = str(info.value)
    assert info.value.status == 401
    assert "HTTP 401" in message
    assert "expired" in message
    assert token not in message


def test_network_error_is_wrapped_and_scrubbed(client, session) -> None:
    token = client.config.access_token
    session.fail(requests.ConnectionError(f"connection reset {token}"))
    with pytest.raises(LinkedInAPIError) as info:
        client.get_userinfo()
    assert "connection reset" in str(info.value)
    assert token not in str(info.value)


def test_non_json_response_raises(client, session) -> None:
    session.add(200, None)
    with pytest.raises(LinkedInAPIError, match="non-JSON"):
        client.get_userinfo()


def test_person_urn_is_cached(client, session) -> None:
    session.add(200, {"sub": "abc"})
    assert client.get_person_urn() == "urn:li:person:abc"
    assert client.get_person_urn() == "urn:li:person:abc"
    assert len(session.calls) == 1


def test_create_ugc_post_returns_the_urn(client, session) -> None:
    session.add(201, {}, headers={"x-restli-id": "urn:li:share:1"})
    assert client.create_ugc_post({"author": "urn:li:person:abc"}) == "urn:li:share:1"
    call = session.calls[0]
    assert call["url"] == "https://api.test/v2/ugcPosts"
    assert call["headers"]["X-Restli-Protocol-Version"] == "2.0.0"
    assert call["json"] == {"author": "urn:li:person:abc"}


def test_create_ugc_post_without_id_warns_about_duplicates(client, session) -> None:
    session.add(201, {})
    with pytest.raises(LinkedInAPIError, match="duplicate"):
        client.create_ugc_post({})


def test_snapshot_paginates_until_no_data(client, session) -> None:
    session.add(200, _page({"Name": "Kubernetes"}))
    session.add(200, _page({"Name": "Terraform"}))
    session.add(404, NO_DATA)
    result = client.get_snapshot("SKILLS", max_pages=10)
    assert result == {
        "domain": "SKILLS",
        "pages": 2,
        "complete": True,
        "records": [{"Name": "Kubernetes"}, {"Name": "Terraform"}],
    }
    assert [call["params"]["start"] for call in session.calls] == [0, 1, 2]
    first = session.calls[0]
    assert first["url"] == "https://api.test/rest/memberSnapshotData"
    assert first["params"] == {"q": "criteria", "domain": "SKILLS", "start": 0}
    assert first["headers"]["Linkedin-Version"] == SNAPSHOT_API_VERSION
    assert first["headers"]["Authorization"] == f"Bearer {client.config.portability_token}"


def test_snapshot_stops_on_an_empty_page(client, session) -> None:
    session.add(200, _page({"Name": "Kubernetes"}))
    session.add(200, {"elements": []})
    result = client.get_snapshot("SKILLS", max_pages=10)
    assert result["complete"] is True
    assert result["pages"] == 1


def test_snapshot_reports_incomplete_at_the_page_limit(client, session) -> None:
    session.add(200, _page({"Name": "A"}))
    session.add(200, _page({"Name": "B"}))
    result = client.get_snapshot("SKILLS", max_pages=2)
    assert result["complete"] is False
    assert len(result["records"]) == 2


def test_snapshot_propagates_other_errors(client, session) -> None:
    session.add(403, {"message": "Not enough permissions", "status": 403})
    with pytest.raises(LinkedInAPIError, match="HTTP 403"):
        client.get_snapshot("PROFILE", max_pages=5)


def test_member_authorizations_uses_the_portability_token(client, session) -> None:
    session.add(200, {"elements": [{"memberComplianceScopes": ["DMA"]}]})
    assert client.get_member_authorizations()["elements"][0]["memberComplianceScopes"] == ["DMA"]
    call = session.calls[0]
    assert call["url"] == "https://api.test/rest/memberAuthorizations"
    assert call["params"] == {"q": "memberAndApplication"}
    assert call["headers"]["Linkedin-Version"] == SNAPSHOT_API_VERSION
    assert call["headers"]["Authorization"] == f"Bearer {client.config.portability_token}"


def test_portability_403_names_the_portability_app(client, session) -> None:
    session.add(403, {"message": "Not enough permissions to access: partnerApiMemberSnapshotData"})
    with pytest.raises(LinkedInAPIError) as info:
        client.get_snapshot("PROFILE", max_pages=1)
    assert "Member Data Portability (Member) Default Company" in str(info.value)


def test_member_403_keeps_the_generic_hint(client, session) -> None:
    session.add(403, {"message": "Not enough permissions"})
    with pytest.raises(LinkedInAPIError) as info:
        client.get_userinfo()
    assert "lacks the required scope" in str(info.value)
    assert "Default Company" not in str(info.value)


def test_check_writable_in_readonly_mode(config, session) -> None:
    config.readonly = True
    client = LinkedInAPIClient(config, session=session)
    with pytest.raises(PermissionError, match="LINKEDIN_READONLY"):
        client.check_writable("linkedin_create_post")
