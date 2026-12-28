"""A stateful stdio MCP server used by the tests."""

import asyncio

from fastmcp import FastMCP

mcp = FastMCP("counter")
count = 0


@mcp.tool
def increment() -> int:
    """Add one and return the total."""
    global count
    count += 1
    return count


@mcp.tool
def fail() -> str:
    """Always fail."""
    raise ValueError("boom")


@mcp.tool
async def nap(seconds: float = 0) -> str:
    """Wait, then answer."""
    await asyncio.sleep(seconds)
    return "rested"


mcp.run(show_banner=False)
