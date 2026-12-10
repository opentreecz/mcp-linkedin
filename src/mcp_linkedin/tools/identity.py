"""Identity and configuration status tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from mcp_linkedin.api_client import TOKEN_ENV_VARS, LinkedInAPIClient, LinkedInAPIError
from mcp_linkedin.redaction import redact_private

MEMBER_SCOPES = "openid profile email w_member_social"
PORTABILITY_SCOPES = "r_dma_portability_self_serve"


def check_member_token(client: LinkedInAPIClient) -> dict[str, Any]:
    """Check the member token with one /v2/userinfo request."""
    if not client.config.access_token:
        return {"valid": False, "error": f"{TOKEN_ENV_VARS['member']} is not set"}
    try:
        client.get_userinfo()
    except LinkedInAPIError as exc:
        return {"valid": False, "error": str(exc)}
    return {"valid": True}


def check_portability_token(client: LinkedInAPIClient) -> dict[str, Any]:
    """Check the portability token with one DMA authorization request."""
    config = client.config
    if not config.portability_token:
        return {"valid": False, "error": f"{TOKEN_ENV_VARS['portability']} is not set"}
    if config.portability_token == config.access_token:
        return {
            "valid": False,
            "error": (
                f"{TOKEN_ENV_VARS['portability']} has the same value as "
                f"{TOKEN_ENV_VARS['member']}; generate it from the portability app"
            ),
        }
    try:
        client.get_member_authorizations()
    except LinkedInAPIError as exc:
        return {"valid": False, "error": str(exc)}
    return {"valid": True}


def register_identity_tools(mcp: MCPServer, client: LinkedInAPIClient) -> None:
    """Register identity and status tools."""

    @mcp.tool()
    def linkedin_auth_status(verify: bool = False) -> dict[str, Any]:
        """Show which LinkedIn tokens are configured and whether writes are allowed.

        Without verify, makes no API calls. With verify=true, checks each configured
        token against LinkedIn (one request per token) and explains common mix-ups, such
        as the member token pasted as the portability token. Token values are never
        returned. Call it first when a tool reports a missing, expired or wrong token.
        """
        config = client.config
        status: dict[str, Any] = {
            "member_token": {
                "configured": bool(config.access_token),
                "env": TOKEN_ENV_VARS["member"],
                "scopes": MEMBER_SCOPES,
                "tools": ["linkedin_get_userinfo", "linkedin_create_post"],
            },
            "portability_token": {
                "configured": bool(config.portability_token),
                "env": TOKEN_ENV_VARS["portability"],
                "scopes": PORTABILITY_SCOPES,
                "tools": ["linkedin_get_profile_snapshot", "linkedin_plan_profile_changes"],
            },
            "readonly": config.readonly,
            "api_base_url": config.api_base_url,
        }
        if verify:
            status["member_token"]["check"] = check_member_token(client)
            status["portability_token"]["check"] = check_portability_token(client)
        return status

    @mcp.tool()
    def linkedin_get_userinfo(include_private: bool = False) -> dict[str, Any]:
        """Return the identity of the member token owner (OpenID Connect userinfo).

        Fields: sub (member id), person_urn, name, given_name, family_name,
        picture, locale, email, email_verified. The email is redacted unless
        include_private=true.
        """
        try:
            info = client.get_userinfo()
        except LinkedInAPIError as exc:
            raise ToolError(f"linkedin_get_userinfo failed: {exc}") from exc
        if info.get("sub"):
            info["person_urn"] = f"urn:li:person:{info['sub']}"
        return info if include_private else redact_private(info)
