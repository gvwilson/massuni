"""Coverage tests for module entry points, dispatchers, and test helpers."""

from __future__ import annotations

import contextlib
import io
import runpy
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import massuni
from massuni import from_cmd, to, utils
from test_shared_options import scenario

ROOT = Path(__file__).resolve().parent.parent
with (ROOT / "pyproject.toml").open("rb") as _handle:
    SCRIPTS = tomllib.load(_handle)["project"]["scripts"]

COMMANDS = sorted(SCRIPTS)


def _module_name(command: str) -> str:
    if command == "from":
        return "from_cmd"
    return command.replace("-", "_")


@pytest.mark.parametrize("command", COMMANDS)
def test_module_main_version(command: str, monkeypatch: pytest.MonkeyPatch) -> None:
    module_name = _module_name(command)
    full_name = f"massuni.{module_name}"
    assert SCRIPTS[command] == f"{full_name}:main"
    monkeypatch.setattr(sys, "argv", [command, "--version"])
    monkeypatch.delitem(sys.modules, full_name)
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        with pytest.raises(SystemExit) as excinfo:
            runpy.run_module(full_name, run_name="__main__")
    assert excinfo.value.code == utils.EXIT_SUCCESS
    assert massuni.__version__ in out.getvalue(), (command, out.getvalue())
    assert err.getvalue() == "", (command, err.getvalue())


@pytest.mark.parametrize(
    ("module", "command"),
    [(from_cmd, "from"), (to, "to")],
    ids=["from", "to"],
)
def test_dispatcher_returns_success(
    module: Any,
    command: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported: list[str] = []
    dummy = SimpleNamespace(main=lambda: None)

    def fake_import(name: str) -> SimpleNamespace:
        imported.append(name)
        return dummy

    monkeypatch.setattr(module.importlib, "import_module", fake_import)
    monkeypatch.setattr(sys, "argv", [command, "json"])
    with pytest.raises(SystemExit) as excinfo:
        module.main()
    assert excinfo.value.code == utils.EXIT_SUCCESS
    assert imported == [f"massuni.{command}_json"]
    assert sys.argv == [command, "json"]


@pytest.mark.parametrize(
    ("raised", "expected"),
    [(None, 0), ("boom", 1)],
    ids=["none", "string"],
)
def test_cli_run_system_exit_codes(
    raised: object,
    expected: int,
    cli,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    echo = sys.modules["massuni.echo"]

    def fake_main() -> None:
        raise SystemExit(raised)

    monkeypatch.setattr(echo, "main", fake_main)
    code, out, err = cli("echo")
    assert code == expected
    assert out == ""
    assert err == ""


def test_scenario_rejects_unknown_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(AssertionError, match="no scenario for not-a-tool"):
        scenario("not-a-tool", str(tmp_path), monkeypatch)
