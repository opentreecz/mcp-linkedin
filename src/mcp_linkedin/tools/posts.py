"""Posting tools backed by Share on LinkedIn (w_member_social)."""

from __future__ import annotations

from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from mcp_linkedin.api_client import LinkedInAPIClient, LinkedInAPIError

MAX_POST_CHARS = 3000
AUTHOR_PLACEHOLDER = "urn:li:person:<resolved when publishing>"

Visibility = Literal["PUBLIC", "CONNECTIONS"]


def build_ugc_post(
    author: str,
    text: str,
    visibility: str,
    article_url: str | None = None,
    article_title: str | None = None,
    article_description: str | None = None,
) -> dict[str, Any]:
    """Build a ``/v2/ugcPosts`` request body for a text or article post."""
    if not text.strip():
        raise ValueError("text must not be empty")
    if len(text) > MAX_POST_CHARS:
        raise ValueError(f"text has {len(text)} characters; LinkedIn allows {MAX_POST_CHARS}")
    if visibility not in ("PUBLIC", "CONNECTIONS"):
        raise ValueError("visibility must be PUBLIC or CONNECTIONS")
    if (article_title or article_description) and not article_url:
        raise ValueError("article_title and article_description require article_url")

    content: dict[str, Any] = {"shareCommentary": {"text": text}, "shareMediaCategory": "NONE"}
    if article_url:
        media: dict[str, Any] = {"status": "READY", "originalUrl": article_url}
        if article_title:
            media["title"] = {"text": article_title}
        if article_description:
            media["description"] = {"text": article_description}
        content["shareMediaCategory"] = "ARTICLE"
        content["media"] = [media]

    return {
        "author": author,
        "lifecycleState": "PUBLISHED",
        "specificContent": {"com.linkedin.ugc.ShareContent": content},
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": visibility},
    }


def register_post_tools(mcp: MCPServer, client: LinkedInAPIClient) -> None:
    """Register posting tools."""

    @mcp.tool()
    def linkedin_create_post(
        text: str,
        visibility: Visibility = "PUBLIC",
        article_url: str | None = None,
        article_title: str | None = None,
        article_description: str | None = None,
        confirm: bool = False,
    ) -> dict[str, Any]:
        """Publish a post on the member's LinkedIn feed (Share on LinkedIn).

        Without confirm=true nothing is sent: the tool returns the exact request
        for review. Set confirm=true only after the user has approved the exact
        text. visibility is PUBLIC (anyone) or CONNECTIONS (1st-degree only);
        article_url attaches a link. Blocked when LINKEDIN_READONLY is enabled.
        LinkedIn allows 150 requests per member per day.
        """
        try:
            payload = build_ugc_post(
                AUTHOR_PLACEHOLDER,
                text,
                visibility,
                article_url,
                article_title,
                article_description,
            )
        except ValueError as exc:
            raise ToolError(f"linkedin_create_post failed: {exc}") from exc
        if not confirm:
            return {
                "published": False,
                "readonly": client.config.readonly,
                "preview": payload,
                "next_step": "Show the text to the user; call again with confirm=true to publish.",
            }
        try:
            client.check_writable("linkedin_create_post")
            payload["author"] = client.get_person_urn()
            post_urn = client.create_ugc_post(payload)
        except (LinkedInAPIError, PermissionError) as exc:
            raise ToolError(f"linkedin_create_post failed: {exc}") from exc
        return {
            "published": True,
            "post_urn": post_urn,
            "url": f"https://www.linkedin.com/feed/update/{post_urn}/",
        }
