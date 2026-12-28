"""Build one Code Mode server in front of every configured MCP server."""

from __future__ import annotations

from functools import partial
from pathlib import Path

from fastmcp import FastMCP
from fastmcp.experimental.transforms.code_mode import (
    CodeMode,
    MontySandboxProvider,
    SandboxProvider,
)
from fastmcp.server.providers.proxy import FastMCPProxy
from starlette.requests import Request
from starlette.responses import JSONResponse

from .backends import Backends
from .config import load_config


def build_server(
    config_path: str | Path = "mcp.json",
    *,
    name: str = "code-mode",
    sandbox_provider: SandboxProvider | None = None,
) -> FastMCP:
    """Create the server.

    Tools are exposed to sandboxed code as ``<server name>_<tool name>``. Code runs
    in FastMCP's Monty sandbox unless ``sandbox_provider`` replaces it.
    """
    config = load_config(config_path)
    settings = config.settings
    backends = Backends(config.servers, settings.exclude_tools)
    server = FastMCP(
        name,
        lifespan=backends.lifespan,
        transforms=[
            CodeMode(
                sandbox_provider=sandbox_provider or MontySandboxProvider(),
                max_tool_calls=settings.max_tool_calls,
                wall_clock_timeout_secs=settings.timeout_seconds,
            )
        ],
    )
    for server_name in config.servers.mcpServers:
        proxy = FastMCPProxy(
            client_factory=partial(backends.get, server_name), name=server_name
        )
        server.mount(proxy, namespace=server_name)
    if settings.exclude_tools:
        server.disable(names=settings.exclude_tools, components={"tool"})

    @server.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> JSONResponse:
        unreachable = await backends.unreachable()
        return JSONResponse(
            {"unreachable": unreachable}, status_code=503 if unreachable else 200
        )

    return server
