import pytest

from code_mode.config import expand_variables, load_config


def test_expands_variables(monkeypatch):
    monkeypatch.setenv("SET", "yes")
    monkeypatch.delenv("UNSET", raising=False)
    assert expand_variables({"a": ["${SET}/x", "${UNSET:-./w}", 1]}) == {
        "a": ["yes/x", "./w", 1]
    }
    with pytest.raises(ValueError, match="UNSET"):
        expand_variables("${UNSET}")


def test_skips_disabled_servers(write_config):
    path = write_config(
        {
            "a": {"command": "a"},
            "b": {"command": "b", "args": ["${MISSING_TOKEN}"], "disabled": True},
            "c": {"url": "https://example.com/mcp"},
        }
    )
    assert list(load_config(path).servers.mcpServers) == ["a", "c"]


def test_resolves_folders_against_the_config_file(write_config, tmp_path):
    (tmp_path / "work").mkdir()
    path = write_config({"a": {"command": "a"}, "b": {"command": "b", "cwd": "./work"}})
    servers = load_config(path).servers.mcpServers
    assert servers["a"].cwd == str(tmp_path)
    assert servers["b"].cwd == str(tmp_path / "work")

    with pytest.raises(ValueError, match="'a' does not exist"):
        load_config(write_config({"a": {"command": "a", "cwd": "./missing"}}))


def test_rejects_unknown_setting(write_config):
    with pytest.raises(ValueError, match="maxTools"):
        load_config(write_config({"a": {"command": "a"}}, maxTools=5))


def test_rejects_empty_config(write_config):
    with pytest.raises(ValueError, match="No enabled servers"):
        load_config(write_config({}))
