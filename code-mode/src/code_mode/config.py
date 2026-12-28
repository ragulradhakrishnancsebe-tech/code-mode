"""Load an ``mcp.json`` file: standard ``mcpServers`` plus a ``codeMode`` section."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from fastmcp.mcp_config import MCPConfig, StdioMCPServer
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

_VARIABLE = re.compile(r"\$\{(\w+)(?::-([^}]*))?\}")


class CodeModeSettings(BaseModel):
    """The optional ``codeMode`` section."""

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    exclude_tools: set[str] = Field(default_factory=set)
    max_tool_calls: int | None = Field(default=50, gt=0)
    timeout_seconds: float | None = Field(default=120, gt=0)


class Config(BaseModel):
    servers: MCPConfig
    settings: CodeModeSettings


def expand_variables(value: Any) -> Any:
    """Replace ``${VAR}`` and ``${VAR:-default}`` in every string of a JSON value."""
    if isinstance(value, dict):
        return {key: expand_variables(item) for key, item in value.items()}
    if isinstance(value, list):
        return [expand_variables(item) for item in value]
    if not isinstance(value, str):
        return value

    def replace(match: re.Match[str]) -> str:
        name, default = match.groups()
        resolved = os.environ.get(name) or default
        if resolved is None:
            raise ValueError(f"Environment variable {name} is not set")
        return resolved

    return _VARIABLE.sub(replace, value)


def load_config(path: str | Path) -> Config:
    """Read a config file. Servers marked ``"disabled": true`` are left out."""
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Config file not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8-sig"))

    enabled = {
        name: expand_variables(server)
        for name, server in raw.get("mcpServers", {}).items()
        if not server.get("disabled", False)
    }
    if not enabled:
        raise ValueError(f"No enabled servers under 'mcpServers' in {path}")

    servers = MCPConfig.from_dict({"mcpServers": enabled})
    for name, server in servers.mcpServers.items():
        # MCP hosts start us from arbitrary folders, so resolve relative paths
        # against the config file instead of the current directory.
        if isinstance(server, StdioMCPServer):
            cwd = path.parent / (server.cwd or ".")
            if not cwd.is_dir():
                raise ValueError(f"Folder for server {name!r} does not exist: {cwd}")
            server.cwd = str(cwd)

    return Config(
        servers=servers,
        settings=CodeModeSettings.model_validate(raw.get("codeMode", {})),
    )
