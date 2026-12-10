"""HTTP client for the LinkedIn APIs used by mcp_linkedin.

Every LinkedIn endpoint the server calls lives in this module:

- ``GET  /v2/userinfo``              OpenID Connect identity (member token)
- ``POST /v2/ugcPosts``              Share on LinkedIn (member token)
- ``GET  /rest/memberSnapshotData``  DMA Member Data Portability (portability token)
- ``GET  /rest/memberAuthorizations`` DMA grant check (portability token)
"""

from __future__ import annotations

from typing import Any, Literal

import requests

from mcp_linkedin.config import Config
from mcp_linkedin.redaction import scrub_secrets

# The Member Snapshot API accepts only this version; any other value fails
# with HTTP 426 NONEXISTENT_VERSION.
SNAPSHOT_API_VERSION = "202312"

TokenKind = Literal["member", "portability"]

TOKEN_ENV_VARS: dict[str, str] = {
    "member": "LINKEDIN_ACCESS_TOKEN",
    "portability": "LINKEDIN_PORTABILITY_TOKEN",
}

_STATUS_HINTS: dict[int, str] = {
    401: "the token is invalid or expired; generate a new one",
    403: "the token lacks the required scope, or the app lacks the product",
    426: "LinkedIn rejected the API version header",
    429: "LinkedIn rate limit reached; retry later",
}

PORTABILITY_403_HINT = (
    "LINKEDIN_PORTABILITY_TOKEN has no Member Data Portability grant; generate it from an app "
    "linked to 'Member Data Portability (Member) Default Company' with the scope "
    "r_dma_portability_self_serve"
)


class LinkedInAPIError(Exception):
    """A LinkedIn API request failed."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class LinkedInAPIClient:
    """Minimal client for LinkedIn's REST endpoints."""

    def __init__(self, config: Config, session: requests.Session | None = None) -> None:
        self.config = config
        self.session = session if session is not None else requests.Session()
        self._person_urn: str | None = None

    def check_writable(self, action: str) -> None:
        """Raise PermissionError when the server runs in read-only mode."""
        if self.config.readonly:
            raise PermissionError(f"{action} is blocked because LINKEDIN_READONLY is enabled")

    # Identity: Sign In with LinkedIn using OpenID Connect

    def get_userinfo(self) -> dict[str, Any]:
        """Return the OpenID Connect claims of the member token owner."""
        return self._json(self._request("GET", "/v2/userinfo", "member"))

    def get_person_urn(self) -> str:
        """Return ``urn:li:person:<id>`` of the member token owner (cached)."""
        if self._person_urn is None:
            subject = self.get_userinfo().get("sub")
            if not subject:
                raise LinkedInAPIError("userinfo response has no 'sub' claim")
            self._person_urn = f"urn:li:person:{subject}"
        return self._person_urn

    # Share on LinkedIn

    def create_ugc_post(self, payload: dict[str, Any]) -> str:
        """Publish a UGC post and return the URN of the new post."""
        response = self._request(
            "POST",
            "/v2/ugcPosts",
            "member",
            json=payload,
            headers={"X-Restli-Protocol-Version": "2.0.0"},
        )
        post_urn = response.headers.get("X-RestLi-Id")
        if not post_urn:
            raise LinkedInAPIError(
                f"LinkedIn accepted the post (HTTP {response.status_code}) but returned no "
                "X-RestLi-Id header; check the feed before retrying to avoid a duplicate"
            )
        return post_urn

    # DMA Member Data Portability: Member Snapshot API

    def get_snapshot(self, domain: str, max_pages: int) -> dict[str, Any]:
        """Fetch the pages of one Member Snapshot domain.

        LinkedIn's ``paging.total`` is unreliable for this API, so pages are
        requested until LinkedIn answers "No data found", a page is empty, or
        ``max_pages`` is reached; ``complete`` is False only in the last case.
        """
        records: list[Any] = []
        pages = 0
        complete = False
        for start in range(max_pages):
            try:
                response = self._request(
                    "GET",
                    "/rest/memberSnapshotData",
                    "portability",
                    params={"q": "criteria", "domain": domain, "start": start},
                    headers={"Linkedin-Version": SNAPSHOT_API_VERSION},
                )
            except LinkedInAPIError as exc:
                if _is_end_of_data(exc):
                    complete = True
                    break
                raise
            page_records = [
                record
                for element in self._json(response).get("elements", [])
                for record in element.get("snapshotData", [])
            ]
            if not page_records:
                complete = True
                break
            records.extend(page_records)
            pages += 1
        return {"domain": domain, "pages": pages, "complete": complete, "records": records}

    def get_member_authorizations(self) -> dict[str, Any]:
        """Return the member's DMA authorizations; succeeds only for a portability token."""
        return self._json(
            self._request(
                "GET",
                "/rest/memberAuthorizations",
                "portability",
                params={"q": "memberAndApplication"},
                headers={"Linkedin-Version": SNAPSHOT_API_VERSION},
            )
        )

    # Internals

    def _request(
        self,
        method: str,
        path: str,
        token_kind: TokenKind,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        request_headers = {"Authorization": f"Bearer {self._token(token_kind)}"}
        if headers:
            request_headers.update(headers)
        try:
            response = self.session.request(
                method,
                f"{self.config.api_base_url}{path}",
                params=params,
                json=json,
                headers=request_headers,
                timeout=self.config.timeout,
            )
        except requests.RequestException as exc:
            raise LinkedInAPIError(self._scrub(f"{method} {path} failed: {exc}")) from exc
        if response.status_code >= 400:
            raise LinkedInAPIError(
                self._error_message(method, path, response, token_kind),
                status=response.status_code,
            )
        return response

    def _token(self, kind: TokenKind) -> str:
        token = self.config.access_token if kind == "member" else self.config.portability_token
        if not token:
            raise LinkedInAPIError(f"{TOKEN_ENV_VARS[kind]} is not set")
        return token

    def _json(self, response: requests.Response) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError as exc:
            raise LinkedInAPIError(
                f"LinkedIn returned a non-JSON response (HTTP {response.status_code})"
            ) from exc
        if not isinstance(body, dict):
            raise LinkedInAPIError("LinkedIn returned an unexpected JSON payload")
        return body

    def _error_message(
        self, method: str, path: str, response: requests.Response, token_kind: TokenKind
    ) -> str:
        detail = response.text[:500]
        try:
            body = response.json()
        except ValueError:
            body = None
        if isinstance(body, dict):
            detail = str(body.get("message") or body.get("error_description") or body)
        message = f"{method} {path} returned HTTP {response.status_code}: {detail}"
        if response.status_code == 403 and token_kind == "portability":
            hint: str | None = PORTABILITY_403_HINT
        else:
            hint = _STATUS_HINTS.get(response.status_code)
        if hint:
            message = f"{message} ({hint})"
        return self._scrub(message)

    def _scrub(self, text: str) -> str:
        return scrub_secrets(text, (self.config.access_token, self.config.portability_token))


def _is_end_of_data(exc: LinkedInAPIError) -> bool:
    # LinkedIn ends the page sequence with "No data found for this memberId".
    return "no data found" in str(exc).lower()
