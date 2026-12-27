"""The Docker image installs from requirements.txt, so it must not go stale."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


def without_comments(text):
    return [line for line in text.splitlines() if not line.startswith("#")]


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not installed")
def test_requirements_match_the_lock_file():
    current = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    command = current.splitlines()[1].removeprefix("#").split()
    assert command[:2] == ["uv", "export"]
    fresh = subprocess.run(
        command[: command.index("--output-file")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert fresh.returncode == 0, fresh.stderr
    assert without_comments(current) == without_comments(fresh.stdout), (
        f"requirements.txt is out of date. Run: {' '.join(command)}"
    )
