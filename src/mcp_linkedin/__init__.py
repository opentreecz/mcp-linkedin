"""MCP server for a LinkedIn member profile."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("mcp-linkedin")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0.dev0"
