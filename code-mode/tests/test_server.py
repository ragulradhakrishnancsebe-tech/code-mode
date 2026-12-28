import asyncio
import sys
import time

import httpx2
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from code_mode import build_server

META_TOOLS = {"search", "get_schema", "execute"}


class OneCallSandbox:
    """Stands in for a real sandbox: the code is the name of a tool to call."""

    async def run(self, code, *, inputs=None, external_functions=None):
        return await external_functions["call_tool"](code, {})


async def test_only_meta_tools_are_listed(write_config, counter):
    async with Client(build_server(write_config({"counter": counter}))) as client:
        assert {tool.name for tool in await client.list_tools()} == META_TOOLS
        found = await client.call_tool("search", {"query": "add one total"})
        assert "counter_increment" in found.content[0].text


async def test_backend_state_survives_between_calls(write_config, counter):
    async with Client(build_server(write_config({"counter": counter}))) as client:
        totals = [
            (await client.call_tool("counter_increment", {})).data for _ in range(3)
        ]
    assert totals == [1, 2, 3]


async def test_excluded_tools_cannot_be_found_or_called(write_config, counter, caplog):
    path = write_config(
        {"counter": counter}, excludeTools=["counter_increment", "counter_typo"]
    )
    server = build_server(path, sandbox_provider=OneCallSandbox())
    async with Client(server) as client:
        found = await client.call_tool("search", {"query": "add one total"})
        assert "counter_increment" not in found.content[0].text
        with pytest.raises(ToolError, match="Unknown tool"):
            await client.call_tool("counter_increment", {})
        with pytest.raises(ToolError, match="Unknown tool"):
            await client.call_tool("execute", {"code": "counter_increment"})

        allowed = await client.call_tool("execute", {"code": "counter_nap"})
        assert "rested" in allowed.content[0].text

    warnings = [r.getMessage() for r in caplog.records if r.name == "code_mode.backends"]
    assert warnings == ["excludeTools: no tool is named 'counter_typo'"]


async def test_server_timeout_is_applied(write_config, counter):
    path = write_config({"counter": {**counter, "timeout": 500}})
    async with Client(build_server(path)) as client:
        with pytest.raises(ToolError, match="(?i)timed out"):
            await client.call_tool("counter_nap", {"seconds": 20})


async def test_missing_server_does_not_stop_the_others(write_config, counter):
    servers = {"counter": counter, "missing": {"command": "no-such-command-xyz"}}
    async with Client(build_server(write_config(servers))) as client:
        assert (await client.call_tool("counter_increment", {})).data == 1
        found = await client.call_tool("search", {"query": "add one total"})
        assert "counter_increment" in found.content[0].text


async def test_cancelled_request_does_not_cancel_the_connection(write_config, counter):
    async with Client(build_server(write_config({"counter": counter}))) as client:
        with pytest.raises(TimeoutError):  # The backend needs longer to start.
            await asyncio.wait_for(client.list_tools(), 0.1)
        assert (await client.call_tool("counter_increment", {})).data == 1


HANGING = {"command": sys.executable, "args": ["-c", "import time; time.sleep(60)"]}


async def test_hanging_server_does_not_delay_startup_or_shutdown(write_config):
    start = time.perf_counter()
    async with Client(build_server(write_config({"hanging": HANGING}))):
        pass
    assert time.perf_counter() - start < 15


async def test_hanging_server_is_given_up_on_once(write_config, monkeypatch):
    monkeypatch.setattr("code_mode.backends.CONNECT_TIMEOUT_SECONDS", 2)
    async with Client(build_server(write_config({"hanging": HANGING}))) as client:
        assert {tool.name for tool in await client.list_tools()} == META_TOOLS
        start = time.perf_counter()
        for _ in range(3):  # Retrying would take at least 2 seconds each time.
            await client.call_tool("search", {"query": "anything"})
        assert time.perf_counter() - start < 2


async def test_health_reports_servers_that_do_not_answer(write_config, counter):
    async def health(servers):
        server = build_server(write_config(servers))
        async with Client(server):  # Starts the backends.
            transport = httpx2.ASGITransport(app=server.http_app())
            async with httpx2.AsyncClient(transport=transport, base_url="http://t") as web:
                response = await web.get("/health")
        return response.status_code, response.json()

    missing = {"command": "no-such-command-xyz"}
    assert await health({"counter": counter}) == (200, {"unreachable": []})
    assert await health({"counter": counter, "missing": missing}) == (
        503,
        {"unreachable": ["missing"]},
    )
