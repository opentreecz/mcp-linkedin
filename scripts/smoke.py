#!/usr/bin/env python3
"""End-to-end MCP smoke test that needs no LinkedIn credentials.

Connects to the server, checks that every tool is registered and calls the
tools that work without the LinkedIn API:

    python scripts/smoke.py --stdio "mcp-linkedin --env-file .env"
    python scripts/smoke.py --url http://127.0.0.1:8000/mcp
"""

from __future__ import annotations

import argparse
import asyncio
import os
import shlex
import sys
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

EXPECTED_TOOLS = {
    "linkedin_auth_status",
    "linkedin_get_userinfo",
    "linkedin_list_snapshot_domains",
    "linkedin_get_profile_snapshot",
    "linkedin_plan_profile_changes",
    "linkedin_create_post",
}
TIMEOUT_SECONDS = 60


class SmokeTestError(Exception):
    """The server did not behave as expected."""


async def _call(session: ClientSession, name: str, arguments: dict) -> dict:
    result = await session.call_tool(name, arguments)
    if result.is_error:
        raise SmokeTestError(f"{name} returned an error: {result.content}")
    if not isinstance(result.structured_content, dict):
        raise SmokeTestError(f"{name} returned no structured content")
    return result.structured_content


async def run(args: argparse.Namespace) -> None:
    async with AsyncExitStack() as stack:
        if args.url:
            read, write = await stack.enter_async_context(streamable_http_client(args.url))
        else:
            command, *command_args = shlex.split(args.stdio)
            params = StdioServerParameters(
                command=command,
                args=command_args,
                env={**os.environ, "LINKEDIN_READONLY": "true"},
            )
            read, write = await stack.enter_async_context(stdio_client(params))
        session = await stack.enter_async_context(ClientSession(read, write))

        init = await session.initialize()
        server = init.server_info
        print(f"connected: {server.name} {server.version} (protocol {init.protocol_version})")

        names = {tool.name for tool in (await session.list_tools()).tools}
        missing = EXPECTED_TOOLS - names
        if missing:
            raise SmokeTestError(f"missing tools: {sorted(missing)}")
        print(f"tools: {len(names)} registered")

        status = await _call(session, "linkedin_auth_status", {})
        if "readonly" not in status:
            raise SmokeTestError(f"unexpected linkedin_auth_status result: {status}")

        preview = await _call(session, "linkedin_create_post", {"text": "smoke test"})
        if preview.get("published") is not False:
            raise SmokeTestError(f"linkedin_create_post published without confirm: {preview}")
    print("smoke test passed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--stdio", metavar="COMMAND", help="command line that starts the server (one quoted string)"
    )
    target.add_argument("--url", help="streamable-http endpoint, e.g. http://127.0.0.1:8000/mcp")
    args = parser.parse_args()
    try:
        asyncio.run(asyncio.wait_for(run(args), timeout=TIMEOUT_SECONDS))
    except SmokeTestError as exc:
        print(f"smoke test failed: {exc}", file=sys.stderr)
        return 1
    except asyncio.TimeoutError:
        print(f"smoke test failed: no result within {TIMEOUT_SECONDS} s", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
