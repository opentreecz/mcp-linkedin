"""Shared fixtures for mcp_linkedin tests. No test touches the network."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from requests.structures import CaseInsensitiveDict

from mcp_linkedin.api_client import LinkedInAPIClient
from mcp_linkedin.config import Config
from mcp_linkedin.server import create_server


class FakeResponse:
    """The subset of ``requests.Response`` used by LinkedInAPIClient."""

    def __init__(
        self, status_code: int, body: Any = None, headers: dict[str, str] | None = None
    ) -> None:
        self.status_code = status_code
        self._body = body
        self.headers = CaseInsensitiveDict(headers or {})
        self.text = "" if body is None else json.dumps(body)

    def json(self) -> Any:
        if self._body is None:
            raise ValueError("response has no JSON body")
        return self._body


class FakeSession:
    """Records requests and replays queued responses or exceptions in order."""

    def __init__(self) -> None:
        self.queue: list[FakeResponse | Exception] = []
        self.calls: list[dict[str, Any]] = []

    def add(
        self, status_code: int = 200, body: Any = None, headers: dict[str, str] | None = None
    ) -> FakeSession:
        self.queue.append(FakeResponse(status_code, body, headers))
        return self

    def fail(self, exc: Exception) -> FakeSession:
        self.queue.append(exc)
        return self

    def request(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        if not self.queue:
            raise AssertionError(f"unexpected request: {method} {url}")
        item = self.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def config() -> Config:
    return Config(
        access_token="member-token-value",
        portability_token="portability-token-value",
        api_base_url="https://api.test",
        timeout=5.0,
        readonly=False,
    )


@pytest.fixture
def session() -> FakeSession:
    return FakeSession()


@pytest.fixture
def client(config: Config, session: FakeSession) -> LinkedInAPIClient:
    return LinkedInAPIClient(config, session=session)  # type: ignore[arg-type]


@pytest.fixture
def server(config: Config, client: LinkedInAPIClient):
    return create_server(config, client=client)


@pytest.fixture
def call():
    """Call a tool through FastMCP and return its structured result."""

    def _call(server, name: str, arguments: dict[str, Any] | None = None) -> Any:
        result = asyncio.run(server.call_tool(name, arguments or {}))
        if isinstance(result, tuple):
            content, structured = result
            if structured is not None:
                return structured
            result = content
        return json.loads(result[0].text)

    return _call
