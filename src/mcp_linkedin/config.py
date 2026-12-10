"""Configuration handling for mcp_linkedin."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_API_BASE_URL = "https://api.linkedin.com"

_TRUE = ("1", "true", "yes", "on")
_FALSE = ("0", "false", "no", "off")


def _bool_from_env(key: str, default: bool) -> bool:
    raw = os.getenv(key, "").strip().lower()
    if not raw:
        return default
    if raw in _TRUE:
        return True
    if raw in _FALSE:
        return False
    raise ValueError(f"{key} must be one of {', '.join(_TRUE + _FALSE)}; got {raw!r}")


def _float_from_env(key: str, default: float) -> float:
    raw = os.getenv(key, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{key} must be a number; got {raw!r}") from None
    if value <= 0:
        raise ValueError(f"{key} must be greater than 0; got {raw!r}")
    return value


@dataclass
class Config:
    """LinkedIn MCP configuration settings."""

    # Member app token: openid profile email w_member_social
    access_token: str = field(default="", repr=False)
    # Portability app token: r_dma_portability_self_serve
    portability_token: str = field(default="", repr=False)
    api_base_url: str = DEFAULT_API_BASE_URL
    timeout: float = 30.0
    readonly: bool = False

    @classmethod
    def from_env(cls) -> Config:
        """Build the configuration from LINKEDIN_* environment variables.

        Raises ValueError on malformed values instead of falling back silently.
        """
        base_url = os.getenv("LINKEDIN_API_BASE_URL", "").strip() or DEFAULT_API_BASE_URL
        return cls(
            access_token=os.getenv("LINKEDIN_ACCESS_TOKEN", "").strip(),
            portability_token=os.getenv("LINKEDIN_PORTABILITY_TOKEN", "").strip(),
            api_base_url=base_url.rstrip("/"),
            timeout=_float_from_env("LINKEDIN_TIMEOUT", 30.0),
            readonly=_bool_from_env("LINKEDIN_READONLY", False),
        )
