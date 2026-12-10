"""Identity and configuration status tools."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from mcp_linkedin.api_client import TOKEN_ENV_VARS, LinkedInAPIClient, LinkedInAPIError
from mcp_linkedin.redaction import redact_private

MEMBER_SCOPES = "openid profile email w_member_social"
PORTABILITY_SCOPES = "r_dma_portability_self_serve"


def register_identity_tools(mcp: MCPServer, client: LinkedInAPIClient) -> None:
    """Register identity and status tools."""

    @mcp.tool()
    def linkedin_auth_status() -> dict[str, Any]:
        """Show which LinkedIn tokens are configured and whether writes are allowed.

        Makes no API calls and never returns token values. Call it first when a
        tool reports a missing or expired token.
        """
        config = client.config
        return {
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
