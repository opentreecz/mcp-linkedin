"""MCP server entry point for mcp_linkedin."""

from __future__ import annotations

import argparse
import logging
import os
import sys

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from mcp_linkedin import __version__
from mcp_linkedin.api_client import LinkedInAPIClient
from mcp_linkedin.config import Config
from mcp_linkedin.tools.identity import register_identity_tools
from mcp_linkedin.tools.posts import register_post_tools
from mcp_linkedin.tools.profile import register_profile_tools

# Log to stderr only; stdout carries the stdio JSON-RPC stream.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("mcp_linkedin")

INSTRUCTIONS = (
    "LinkedIn MCP Server.\n"
    "Reads the authenticated member's LinkedIn data and publishes posts through LinkedIn's "
    "official APIs. linkedin_get_userinfo (identity) and linkedin_create_post use the member "
    "token; linkedin_get_profile_snapshot reads profile sections (headline, about, positions, "
    "education, skills, ...) through the EU DMA Member Data Portability API with a separate "
    "token. linkedin_auth_status shows which tokens are configured.\n"
    "IMPORTANT: LinkedIn's API does not allow editing profile sections. To change the profile, "
    "call linkedin_plan_profile_changes with the desired values and give the user the returned "
    "plan to apply on linkedin.com. Never claim a profile section was updated.\n"
    "linkedin_create_post returns a preview unless confirm=true; publish only after the user "
    "approves the exact text. Private data (email, phone, address, birth date) is redacted "
    "unless include_private=true."
)

# DNS rebinding protection for the HTTP transports: only loopback Host and Origin headers
# are accepted, also when the server binds 0.0.0.0 inside a container. The SDK enables
# this on its own only when the bind host itself is a loopback address.
LOOPBACK_ONLY = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"],
)


def create_server(config: Config, client: LinkedInAPIClient | None = None) -> MCPServer:
    """Create the MCP server with every LinkedIn tool registered."""
    mcp = MCPServer(name="linkedin", version=__version__, instructions=INSTRUCTIONS)
    api_client = client if client is not None else LinkedInAPIClient(config)

    register_identity_tools(mcp, api_client)
    register_profile_tools(mcp, api_client)
    register_post_tools(mcp, api_client)

    return mcp


def main(argv: list[str] | None = None) -> None:
    """CLI entry point for running the LinkedIn MCP server."""
    parser = argparse.ArgumentParser(prog="mcp-linkedin", description="MCP server for LinkedIn")
    parser.add_argument(
        "--env-file", default=None, help="Path to a .env file (default: ./.env if present)"
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="MCP transport (default: stdio)",
    )
    parser.add_argument(
        "--host", default="127.0.0.1", help="Bind host for HTTP transports (default: 127.0.0.1)"
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="Bind port for HTTP transports (default: 8000)"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    if args.env_file:
        if not os.path.isfile(args.env_file):
            parser.error(f"env file not found: {args.env_file}")
        load_dotenv(args.env_file, override=True)
    else:
        load_dotenv()

    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))

    server = create_server(config)
    logger.info(
        "Starting LinkedIn MCP server %s (transport=%s, readonly=%s)",
        __version__,
        args.transport,
        config.readonly,
    )
    if args.transport == "stdio":
        server.run(transport="stdio")
    else:
        server.run(
            transport=args.transport,
            host=args.host,
            port=args.port,
            transport_security=LOOPBACK_ONLY,
        )


if __name__ == "__main__":
    main()
