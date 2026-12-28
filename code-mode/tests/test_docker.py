"""Tests of the built image, where the model's code runs in the Monty sandbox."""

import shutil
import subprocess
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError

IMAGE = "code-mode"


def image_ready():
    return (
        shutil.which("docker") is not None
        and subprocess.run(
            ["docker", "image", "inspect", IMAGE], capture_output=True
        ).returncode
        == 0
    )


pytestmark = pytest.mark.skipif(
    not image_ready(), reason=f"Docker is not running or {IMAGE!r} is not built"
)


def connect(*options):
    return Client(StdioTransport("docker", ["run", "-i", "--rm", *options, IMAGE]))


@pytest.fixture
def counter_options(write_config):
    """Options that make the container serve the counter test server."""

    def options(**settings):
        counter = {"command": "python", "args": ["/tests/counter_server.py"]}
        config = write_config({"counter": counter}, **settings)
        tests = Path(__file__).parent
        return ["-v", f"{config}:/app/mcp.json:ro", "-v", f"{tests}:/tests:ro"]

    return options


async def test_code_chains_tools_and_catches_their_errors(counter_options):
    code = """
total = await call_tool("counter_increment", {})
try:
    await call_tool("counter_fail", {})
except Exception as exc:
    return f"{total['result']} then {exc}"
"""
    async with connect(*counter_options()) as client:
        result = await client.call_tool("execute", {"code": code})
    assert result.content[0].text.startswith("1 then ")
    assert "boom" in result.content[0].text


async def test_code_cannot_leave_the_sandbox(counter_options):
    attempts = {
        "return open('/etc/passwd').read()": "PermissionError",
        "import os\nreturn os.listdir('/')": "PermissionError",
        "import os\nreturn dict(os.environ)": "not supported",
        "import subprocess": "ModuleNotFoundError",
        "import socket": "ModuleNotFoundError",
        "return len('a' * 10**9)": "MemoryError",
    }
    async with connect(*counter_options()) as client:
        for code, error in attempts.items():
            with pytest.raises(ToolError, match=error):
                await client.call_tool("execute", {"code": code})


async def test_endless_code_is_stopped(counter_options):
    async with connect(*counter_options(timeoutSeconds=2)) as client:
        with pytest.raises(ToolError, match="wall-clock limit"):
            await client.call_tool("execute", {"code": "while True:\n    pass"})
        result = await client.call_tool("execute", {"code": "return 1 + 1"})
        assert result.content[0].text == "2"


async def test_bundled_servers_start_without_network():
    async with connect("--network", "none") as client:
        found = await client.call_tool("search", {"query": "navigate write file code"})
    tools = found.content[0].text
    assert "playwright_browser_navigate" in tools
    assert "filesystem_write_file" in tools
    assert "browser_run_code_unsafe" not in tools
