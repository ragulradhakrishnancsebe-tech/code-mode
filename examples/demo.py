"""End-to-end demo: browse with Playwright, save with filesystem.

Run from the project root, after the setup in README.md:

    uv run python examples/demo.py            # server in Docker
    uv run python examples/demo.py --local    # server without Docker
"""

import asyncio
import os
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

PROJECT = Path(__file__).resolve().parent.parent

OPEN_PAGE = """
return await call_tool("playwright_browser_navigate", {"url": "https://example.com"})
"""

# A separate execute call: it works only if the browser page is still open.
SAVE_PAGE = """
page = await call_tool("playwright_browser_snapshot", {})
await call_tool("filesystem_write_file", {"path": "demo.md", "content": page})
return await call_tool("filesystem_read_text_file", {"path": "demo.md"})
"""


def code_mode_server() -> StdioTransport:
    if "--local" in sys.argv:
        config = str(PROJECT / "mcp.json")
        return StdioTransport(
            sys.executable,
            ["-m", "code_mode", "--config", config],
            env=dict(os.environ),
        )
    workspace = f"{PROJECT / 'workspace'}:/workspace"
    return StdioTransport(
        "docker", ["run", "-i", "--rm", "--init", "-v", workspace, "code-mode"]
    )


async def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252.
    async with Client(code_mode_server()) as client:
        print("Tools the model sees:", [t.name for t in await client.list_tools()])
        found = await client.call_tool("search", {"query": "navigate browser", "limit": 3})
        print("\nsearch:\n" + found.content[0].text)
        await client.call_tool("execute", {"code": OPEN_PAGE})
        saved = await client.call_tool("execute", {"code": SAVE_PAGE})
        print("\nSaved page:\n" + saved.content[0].text)


asyncio.run(main())
