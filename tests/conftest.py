import json
import sys
from pathlib import Path

import pytest


@pytest.fixture
def counter():
    """Config entry for the stateful test server."""
    script = Path(__file__).with_name("counter_server.py")
    return {"command": sys.executable, "args": [str(script)]}


@pytest.fixture
def write_config(tmp_path):
    def write(servers, **settings):
        path = tmp_path / "mcp.json"
        data = {"mcpServers": servers, "codeMode": settings}
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    return write
