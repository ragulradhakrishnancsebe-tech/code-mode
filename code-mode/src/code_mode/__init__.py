"""Expose any set of MCP servers through one FastMCP Code Mode server."""

from .cli import main
from .server import build_server

__all__ = ["build_server", "main"]
