"""Tests for process, help, and lookup-which style commands."""

from __future__ import annotations

import importlib
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from massuni import utils
from massuni.utils import (
    EXIT_ERROR,
    EXIT_FAILURE,
    EXIT_SIGNAL_BASE,
    EXIT_SUCCESS,
    EXIT_TIMEOUT,
)

signal_module = importlib.import_module("massuni.signal")
run_module = importlib.import_module("massuni.run")
which_module = importlib.import_module("massuni.which")


def sample_processes() -> list[dict[str, Any]]:
    return [
        {
            "pid": 10,
            "ppid": 1,
            "user": "alice",
            "cpu": 1.0,
            "mem": 0.5,
            "command": "/usr/bin/python app.py --flag",
        },
        {
            "pid": 20,
            "ppid": 1,
            "user": "bob",
            "cpu": 9.0,
            "mem": 2.0,
            "command": "/sbin/helper",
        },
        {
            "pid": 30,
            "ppid": 1,
            "user": "alice",
            "cpu": 1.0,
            "mem": 0.1,
            "command": "python app.py",
        },
    ]


def test_signal_pid_and_signal_names(monkeypatch, cli, table) -> None:
    calls: list[tuple[int, int]] = []
    monkeypatch.setattr(
        signal_module.os, "kill", lambda pid, number: calls.append((pid, number))
    )
    code, out, err = cli("signal", ["1234"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"pid": 1234, "name": None, "signal": "SIGTERM"}]
    assert calls == [(1234, 15)]
    code, out, _ = cli("signal", ["--signal", "KILL", "1234"])
    assert code == EXIT_SUCCESS and table(out)[0]["signal"] == "SIGKILL"
    code, out, _ = cli("signal", ["--signal", "9", "1234"])
    assert code == EXIT_SUCCESS and table(out)[0]["signal"] == "SIGKILL"
    code, out, _ = cli("signal", ["--signal", "0", "1234"])
    assert code == EXIT_SUCCESS and table(out)[0]["signal"] == "0"
    code, out, _ = cli("signal", ["--signal", "SIG_DFL", "1234"])
    assert code == EXIT_SUCCESS and table(out)[0]["signal"] == "SIG_DFL"
    assert calls[-1] == (1234, 0)
    code, _, err = cli("signal", ["--signal", "BOGUS", "1234"])
    assert code == EXIT_ERROR and "unknown signal" in err


def test_signal_process_names(monkeypatch, cli, table) -> None:
    killed: list[tuple[int, int]] = []
    monkeypatch.setattr(
        signal_module.os, "kill", lambda pid, number: killed.append((pid, number))
    )
    monkeypatch.setattr(utils, "process_rows", sample_processes)
    code, out, err = cli("signal", ["python"])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert [row["pid"] for row in rows] == [10, 30]
    assert all(row["name"] == "python" and row["signal"] == "SIGTERM" for row in rows)
    assert [pid for pid, _ in killed] == [10, 30]
    code, out, _ = cli("signal", ["--reverse", "python"])
    assert code == EXIT_SUCCESS and table(out)[0]["pid"] == 30
    code, _, err = cli("signal", ["missing"])
    assert code == EXIT_ERROR and "no process named" in err
    code, out, _ = cli("signal", ["--force", "missing"])
    assert code == EXIT_SUCCESS and table(out) == []

    monkeypatch.setattr(
        utils,
        "process_rows",
        lambda: [{"pid": 40, "command": "   "}, {"pid": 41, "command": "/bin/true"}],
    )
    killed.clear()
    code, out, err = cli("signal", [""])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"pid": 40, "name": "", "signal": "SIGTERM"}]
    assert killed == [(40, 15)]


def test_signal_errors_and_interactive(monkeypatch, cli, table) -> None:
    def missing(pid: int, number: int) -> None:
        raise ProcessLookupError(pid)

    monkeypatch.setattr(signal_module.os, "kill", missing)
    code, _, err = cli("signal", ["9999"])
    assert code == EXIT_ERROR and "no such process" in err
    code, out, _ = cli("signal", ["--force", "9999"])
    assert code == EXIT_SUCCESS and table(out) == []

    def denied(pid: int, number: int) -> None:
        raise PermissionError(pid, "denied")

    monkeypatch.setattr(signal_module.os, "kill", denied)
    code, _, err = cli("signal", ["9999"])
    assert code == EXIT_ERROR and "permission denied" in err
    code, out, _ = cli("signal", ["--force", "9999"])
    assert code == EXIT_SUCCESS and table(out) == []

    monkeypatch.setattr(utils, "process_rows", sample_processes)

    def denied_named(pid: int, number: int) -> None:
        raise PermissionError(pid, "denied")

    monkeypatch.setattr(signal_module.os, "kill", denied_named)
    code, _, err = cli("signal", ["python"])
    assert code == EXIT_ERROR and "denied" in err
    code, out, _ = cli("signal", ["--force", "python"])
    assert code == EXIT_SUCCESS and table(out) == []

    killed: list[tuple[int, int]] = []
    monkeypatch.setattr(
        signal_module.os, "kill", lambda pid, number: killed.append((pid, number))
    )
    code, out, err = cli("signal", ["--interactive", "1234"], stdin="n\n")
    assert code == EXIT_SUCCESS and killed == [] and "send SIGTERM" in err
    code, out, err = cli("signal", ["--interactive", "python"], stdin="n\nn\n")
    assert code == EXIT_SUCCESS and table(out) == [] and killed == []


def test_monitor(monkeypatch, cli, table) -> None:
    monkeypatch.setattr(utils, "process_rows", sample_processes)
    code, out, err = cli("monitor")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert [row["pid"] for row in rows] == [20, 10, 30]
    code, out, _ = cli("monitor", ["--reverse"])
    assert code == EXIT_SUCCESS and [row["pid"] for row in table(out)] == [30, 10, 20]
    code, _, err = cli("monitor", ["--bogus"])
    assert code == EXIT_ERROR and "unrecognized arguments" in err


def test_run_success_and_return_codes(monkeypatch, cli) -> None:
    recorded: list[tuple[list[str], dict[str, Any]]] = []

    def fake_run(command: list[str], **kwargs: Any) -> SimpleNamespace:
        recorded.append((list(command), kwargs))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(run_module.subprocess, "run", fake_run)
    code, out, err = cli("run", ["echo", "hi"])
    assert code == EXIT_SUCCESS and out == "" and err == ""
    assert recorded[0][0] == ["echo", "hi"]
    assert recorded[0][1]["preexec_fn"] is None
    code, out, err = cli("run", ["--", "echo", "hi"])
    assert code == EXIT_SUCCESS and out == "" and err == ""
    assert recorded[-1][0] == ["echo", "hi"]

    monkeypatch.setattr(
        run_module.subprocess,
        "run",
        lambda command, **kwargs: SimpleNamespace(returncode=3),
    )
    code, _, _ = cli("run", ["false"])
    assert code == 3

    monkeypatch.setattr(
        run_module.subprocess,
        "run",
        lambda command, **kwargs: SimpleNamespace(returncode=-9),
    )
    code, _, _ = cli("run", ["killed"])
    assert code == EXIT_SIGNAL_BASE + 9


def test_run_options_and_errors(monkeypatch, cli) -> None:
    recorded: list[dict[str, Any]] = []

    def fake_run(command: list[str], **kwargs: Any) -> SimpleNamespace:
        recorded.append(kwargs)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(run_module.subprocess, "run", fake_run)
    monkeypatch.setattr(run_module.os, "nice", lambda value: value)
    code, _, _ = cli("run", ["--nice", "5", "--timeout", "2", "sleep", "1"])
    assert code == EXIT_SUCCESS
    assert recorded[-1]["timeout"] == 2
    assert callable(recorded[-1]["preexec_fn"])
    assert recorded[-1]["preexec_fn"]() == 5

    def timeout_run(command: list[str], **kwargs: Any) -> SimpleNamespace:
        raise subprocess.TimeoutExpired(command, float(kwargs.get("timeout") or 0))

    monkeypatch.setattr(run_module.subprocess, "run", timeout_run)
    code, _, err = cli("run", ["--timeout", "1", "sleep", "5"])
    assert code == EXIT_TIMEOUT and "timed out" in err

    def missing_run(command: list[str], **kwargs: Any) -> SimpleNamespace:
        raise FileNotFoundError(command[0])

    monkeypatch.setattr(run_module.subprocess, "run", missing_run)
    code, _, err = cli("run", ["missing-command"])
    assert code == EXIT_ERROR and "command not found" in err

    code, _, err = cli("run")
    assert code == EXIT_ERROR and "missing command" in err
    code, _, err = cli("run", ["--timeout", "0", "echo", "x"])
    assert code == EXIT_ERROR and "positive" in err
    code, _, err = cli("run", ["--nice", "-1", "echo", "x"])
    assert code == EXIT_ERROR and "must not be negative" in err


def test_run_detach(monkeypatch, cli) -> None:
    recorded: list[tuple[list[str], dict[str, Any]]] = []

    def fake_popen(command: list[str], **kwargs: Any) -> SimpleNamespace:
        recorded.append((list(command), kwargs))
        return SimpleNamespace()

    monkeypatch.setattr(run_module.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(run_module.os, "nice", lambda value: value)
    code, _, err = cli("run", ["--detach", "--nice", "2", "sleep", "1"])
    assert code == EXIT_SUCCESS and err == ""
    assert recorded[-1][0] == ["sleep", "1"]
    assert recorded[-1][1]["start_new_session"] is True
    assert recorded[-1][1]["preexec_fn"]() == 2

    def missing_popen(command: list[str], **kwargs: Any) -> SimpleNamespace:
        raise FileNotFoundError(command[0])

    monkeypatch.setattr(run_module.subprocess, "Popen", missing_popen)
    code, _, err = cli("run", ["--detach", "missing-command"])
    assert code == EXIT_ERROR and "command not found" in err


def test_help(cli, table, scalar) -> None:
    code, out, err = cli("help")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    names = {row["tool"] for row in rows}
    assert {"list", "to-json", "from", "help", "archive"} <= names
    assert len(rows) >= 70
    code, out, _ = cli("help", ["list"])
    assert code == EXIT_SUCCESS and "list —" in scalar(out)
    code, out, _ = cli("help", ["json"])
    assert code == EXIT_SUCCESS and "to-json" in {row["tool"] for row in table(out)}
    code, out, _ = cli("help", ["--reverse"])
    assert code == EXIT_SUCCESS and len(table(out)) == len(rows)
    code, _, err = cli("help", ["zzzz-no-match"])
    assert code == EXIT_ERROR and "no tool named or matching" in err


def test_which(monkeypatch, cli, table) -> None:
    monkeypatch.setattr(
        which_module.shutil,
        "which",
        lambda name: f"/bin/{name}" if name == "found" else None,
    )
    code, out, err = cli("which", ["found"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"name": "found", "path": "/bin/found"}]
    code, out, _ = cli("which", ["found", "missing"])
    assert code == EXIT_FAILURE
    assert table(out) == [
        {"name": "found", "path": "/bin/found"},
        {"name": "missing", "path": None},
    ]
    code, out, _ = cli("which", ["--reverse", "found", "missing"])
    assert code == EXIT_FAILURE and table(out)[0]["name"] == "missing"
    code, _, err = cli("which")
    assert code == EXIT_ERROR and "required" in err or "error" in err
