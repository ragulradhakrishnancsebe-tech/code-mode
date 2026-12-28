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


# How compose.yaml starts the image.
START_SCRIPT = [
    *("--user", "root", "--entrypoint", "/app/start.sh"),
    *("--cap-drop", "ALL", "--security-opt", "no-new-privileges"),
    *("--cap-add", "NET_ADMIN", "--cap-add", "SETUID", "--cap-add", "SETGID"),
]


def docker(*args):
    return subprocess.run(
        ["docker", *args], capture_output=True, text=True, check=True
    ).stdout.strip()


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


@pytest.fixture
def private_site():
    """The address of a web server on Docker's private network."""
    serve = ["-m", "http.server", "8080", "--directory", "/app/src"]
    name = docker("run", "-d", "--rm", "--entrypoint", "python", IMAGE, *serve)
    try:
        address = docker(
            "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", name
        )
        yield f"http://{address}:8080/"
    finally:
        docker("rm", "-f", name)


async def test_start_script_blocks_private_addresses(private_site):
    code = f'return await call_tool("playwright_browser_navigate", {{"url": "{private_site}"}})'
    async with connect() as client:  # Shows that only the firewall makes the difference.
        result = await client.call_tool("execute", {"code": code})
        assert "Directory listing" in result.content[0].text
    async with connect(*START_SCRIPT) as client:
        with pytest.raises(ToolError, match="net::ERR_"):
            await client.call_tool("execute", {"code": code})


def test_start_script_deletes_only_old_browser_files():
    script = """
        cd /workspace
        app() { setpriv --reuid app --regid app --clear-groups "$@"; }
        app touch -d '2 days ago' page-2026-01-01T00-00-00-000Z.yml \
            console-2026-01-01T00-00-00-000Z.log page-notes.yml report.md
        app touch page-2026-01-02T00-00-00-000Z.yml
        /app/start.sh --help > /dev/null
        sleep 1
        ls
    """
    options = [*START_SCRIPT, "--entrypoint", "bash"]
    left = docker("run", "--rm", *options, IMAGE, "-c", script).split()
    assert left == ["page-2026-01-02T00-00-00-000Z.yml", "page-notes.yml", "report.md"]
