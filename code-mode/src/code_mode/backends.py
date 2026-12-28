"""Keep one long-lived connection to every configured MCP server."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastmcp import Client, FastMCP
from fastmcp.mcp_config import MCPConfig

logger = logging.getLogger(__name__)

# Without a limit, a server that never answers would block requests forever. It
# is generous because the first `npx` run downloads the package.
CONNECT_TIMEOUT_SECONDS = 60
ANSWER_TIMEOUT_SECONDS = 5


class Backends:
    """One shared client per server, opened when the Code Mode server starts.

    By default a FastMCP proxy opens a new backend session per request, which
    would lose state such as the page open in Playwright.
    """

    def __init__(self, config: MCPConfig, exclude_tools: set[str]) -> None:
        self._clients = {
            name: Client(
                MCPConfig(mcpServers={name: server}),
                init_timeout=CONNECT_TIMEOUT_SECONDS,
            )
            for name, server in config.mcpServers.items()
        }
        self._exclude_tools = exclude_tools
        self._opening: dict[str, asyncio.Task[set[str]]] = {}

    async def get(self, name: str) -> Client:
        """Return the open client, or raise if its server could not be reached."""
        # Shielded so that cancelling one request does not cancel the connection.
        await asyncio.shield(self._opening[name])
        return self._clients[name]

    async def unreachable(self) -> list[str]:
        """Return the names of the servers that do not answer right now."""
        answers = await asyncio.gather(*(self._answers(name) for name in self._clients))
        return [name for name, ok in zip(self._clients, answers, strict=True) if not ok]

    async def _answers(self, name: str) -> bool:
        try:
            async with asyncio.timeout(ANSWER_TIMEOUT_SECONDS):
                # Not a ping: newer MCP versions no longer have it.
                await (await self.get(name)).list_tools()
                return True
        except Exception:
            return False

    @asynccontextmanager
    async def lifespan(self, _: FastMCP) -> AsyncIterator[None]:
        # Connect in the background, because MCP clients give up on a server
        # that is slow to answer its first message.
        self._opening = {
            name: asyncio.create_task(self._open(name)) for name in self._clients
        }
        report = asyncio.create_task(self._report_problems())
        try:
            yield
        finally:
            report.cancel()  # Also cancels connections that are still opening.
            await asyncio.gather(report, return_exceptions=True)
            await asyncio.gather(
                *(client.close() for client in self._clients.values()),
                return_exceptions=True,
            )

    async def _open(self, name: str) -> set[str]:
        """Open one client and return the full names of its tools."""
        client = self._clients[name]
        await client.__aenter__()
        return {f"{name}_{tool.name}" for tool in await client.list_tools()}

    async def _report_problems(self) -> None:
        results = await asyncio.gather(*self._opening.values(), return_exceptions=True)
        available: set[str] = set()
        for name, result in zip(self._opening, results, strict=True):
            if isinstance(result, BaseException):
                logger.warning("Skipping server %r, could not connect: %s", name, result)
            else:
                available |= result
        # A misspelled exclusion would otherwise silently leave a tool usable.
        for tool in sorted(self._exclude_tools - available):
            logger.warning("excludeTools: no tool is named %r", tool)
