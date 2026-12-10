"""Profile tools backed by the DMA Member Data Portability API (read-only)."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from mcp_linkedin.api_client import LinkedInAPIClient, LinkedInAPIError
from mcp_linkedin.domains import PRIVATE_DOMAINS, PROFILE_DOMAINS, resolve_domain
from mcp_linkedin.profile_plan import current_profile, plan_profile_changes
from mcp_linkedin.redaction import redact_private

MAX_PAGES_LIMIT = 100

NO_DATA_NOTE = (
    "No data returned. LinkedIn builds the snapshot after the member consents and some "
    "domains appear later; empty profile sections also return nothing."
)


def register_profile_tools(mcp: MCPServer, client: LinkedInAPIClient) -> None:
    """Register profile read and change-plan tools."""

    @mcp.tool()
    def linkedin_list_snapshot_domains() -> dict[str, Any]:
        """List the Member Snapshot domains readable with linkedin_get_profile_snapshot.

        'profile' domains (headline, about, positions, education, skills, ...) are
        readable by default. 'private' domains (inbox, connections, contacts,
        sign-ins, ads, purchases, ...) require include_private=true.
        """
        return {"profile": sorted(PROFILE_DOMAINS), "private": sorted(PRIVATE_DOMAINS)}

    @mcp.tool()
    def linkedin_get_profile_snapshot(
        domain: str = "PROFILE", include_private: bool = False, max_pages: int = 20
    ) -> dict[str, Any]:
        """Read one section of the member's LinkedIn data (DMA Member Snapshot API).

        Common domains: PROFILE (name, headline, summary, location), POSITIONS,
        EDUCATION, SKILLS, CERTIFICATIONS, LANGUAGES, PROJECTS, RECOMMENDATIONS,
        JOB_SEEKER_PREFERENCES. Contact details (email, phone, address, birth
        date) are redacted unless include_private=true, which private domains
        also require. Read-only: LinkedIn's API cannot edit profile sections.
        """
        if not 1 <= max_pages <= MAX_PAGES_LIMIT:
            raise ToolError(f"max_pages must be between 1 and {MAX_PAGES_LIMIT}")
        try:
            name = resolve_domain(domain, include_private)
            snapshot = client.get_snapshot(name, max_pages)
        except (LinkedInAPIError, PermissionError, ValueError) as exc:
            raise ToolError(f"linkedin_get_profile_snapshot failed: {exc}") from exc
        if not include_private:
            snapshot["records"] = redact_private(snapshot["records"])
        if not snapshot["records"]:
            snapshot["note"] = NO_DATA_NOTE
        elif not snapshot["complete"]:
            snapshot["note"] = f"Stopped after {max_pages} pages; raise max_pages to read the rest."
        return snapshot

    @mcp.tool()
    def linkedin_plan_profile_changes(
        headline: str | None = None,
        summary: str | None = None,
        skills: list[str] | None = None,
    ) -> dict[str, Any]:
        """Compare desired profile values with the live profile and list the edits.

        LinkedIn's API cannot edit profile sections, so this returns a change plan
        for the member to apply on linkedin.com; it never modifies the profile.
        Pass only the fields to check: headline (max 220 characters), summary
        (the About section, max 2,600 characters) and skills (max 100, compared
        case-insensitively).
        """
        if headline is None and summary is None and skills is None:
            raise ToolError("Provide at least one of: headline, summary, skills.")
        try:
            profile = client.get_snapshot("PROFILE", MAX_PAGES_LIMIT)
            skill_records = (
                client.get_snapshot("SKILLS", MAX_PAGES_LIMIT)["records"]
                if skills is not None
                else []
            )
        except LinkedInAPIError as exc:
            raise ToolError(f"linkedin_plan_profile_changes failed: {exc}") from exc
        if not profile["records"]:
            raise ToolError(
                "The PROFILE snapshot is empty; LinkedIn may still be preparing it. Try again later."
            )
        current = current_profile(profile["records"], skill_records)
        return plan_profile_changes(current, headline=headline, summary=summary, skills=skills)
