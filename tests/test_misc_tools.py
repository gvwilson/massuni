"""Tests for miscellaneous commands."""

from __future__ import annotations

import importlib
import os

import pytest

from massuni import utils
from massuni.utils import EXIT_ERROR, EXIT_FAILURE, EXIT_SUCCESS

sleep_module = importlib.import_module("massuni.sleep")
test_module = importlib.import_module("massuni.test")


def test_calc(cli, scalar) -> None:
    code, out, err = cli("calc", ["(2 + 3) * 4"])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == 20
    code, out, _ = cli("calc", ["7", "/", "2"])
    assert code == EXIT_SUCCESS and scalar(out) == 3.5
    code, out, _ = cli("calc", ["2", "**", "3"])
    assert code == EXIT_SUCCESS and scalar(out) == 8
    code, _, err = cli("calc", ["2 > 1"])
    assert code == EXIT_ERROR and "did not produce a number" in err
    code, _, err = cli("calc", ["1 / 0"])
    assert code == EXIT_ERROR and "division by zero" in err
    code, _, err = cli("calc", ["1 +"])
    assert code == EXIT_ERROR and "calc:" in err


def test_echo(cli, scalar) -> None:
    code, out, err = cli("echo", ["hello", "world"])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == "hello world"
    code, out, _ = cli("echo")
    assert code == EXIT_SUCCESS and scalar(out) == ""
    code, out, _ = cli("echo", ["--quiet", "hi"])
    assert code == EXIT_SUCCESS and out == ""
    code, _, err = cli("echo", ["--bogus"])
    assert code == EXIT_ERROR and "unrecognized arguments" in err


def test_expr(cli, scalar) -> None:
    code, out, err = cli("expr", ["2 * 3 == 6"])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) is True
    code, out, _ = cli("expr", ["'a' + 'b'"])
    assert code == EXIT_SUCCESS and scalar(out) == "ab"
    code, out, _ = cli("expr", ["'a' == 'A'", "--ignore-case"])
    assert code == EXIT_SUCCESS and scalar(out) is True
    code, out, _ = cli("expr", ["1 < 2 and not false"])
    assert code == EXIT_SUCCESS and scalar(out) is True
    code, _, err = cli("expr", ["unknown + 1"])
    assert code == EXIT_ERROR and "unknown identifier" in err
    code, _, err = cli("expr", ["1 / 0"])
    assert code == EXIT_ERROR and "division by zero" in err


def test_boolean_commands(cli) -> None:
    assert cli("true")[0] == EXIT_SUCCESS
    assert cli("false")[0] == EXIT_FAILURE
    assert cli("true", ["anything"])[0] == EXIT_SUCCESS
    assert cli("false", ["--ignored"])[0] == EXIT_FAILURE
    code, out, _ = cli("true", ["--version"])
    assert code == EXIT_SUCCESS and "true " in out
    code, out, _ = cli("false", ["--version"])
    assert code == EXIT_SUCCESS and "false " in out


def test_seq(cli, table) -> None:
    code, out, err = cli("seq", ["4"])
    assert code == EXIT_SUCCESS and err == ""
    assert [row["value"] for row in table(out)] == [1, 2, 3, 4]
    code, out, _ = cli("seq", ["2", "4"])
    assert code == EXIT_SUCCESS and [row["value"] for row in table(out)] == [2, 3, 4]
    code, out, _ = cli("seq", ["1", "2", "5"])
    assert code == EXIT_SUCCESS and [row["value"] for row in table(out)] == [1, 3, 5]
    code, out, _ = cli("seq", ["3", "-1", "1"])
    assert code == EXIT_SUCCESS and [row["value"] for row in table(out)] == [3, 2, 1]
    code, out, _ = cli("seq", ["1", "0.5", "2"])
    assert code == EXIT_SUCCESS and [row["value"] for row in table(out)] == [
        1.0,
        1.5,
        2.0,
    ]
    code, out, _ = cli("seq", ["--reverse", "3"])
    assert code == EXIT_SUCCESS and [row["value"] for row in table(out)] == [3, 2, 1]
    code, out, _ = cli("seq", ["5", "1", "3"])
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("seq", ["1", "0", "3"])
    assert code == EXIT_ERROR and "step must not be zero" in err
    code, _, err = cli("seq", ["1", "2", "3", "4"])
    assert code == EXIT_ERROR and "one to three" in err
    code, _, err = cli("seq", ["abc"])
    assert code == EXIT_ERROR and "not a number" in err


def test_sleep(monkeypatch, cli) -> None:
    calls: list[float] = []
    monkeypatch.setattr(
        sleep_module.time, "sleep", lambda seconds: calls.append(seconds)
    )
    code, out, err = cli("sleep", ["0.1", "0.2"])
    assert code == EXIT_SUCCESS and out == "" and err == ""
    assert calls == [0.1, 0.2]
    code, _, err = cli("sleep", ["-1"])
    assert code == EXIT_ERROR and "must not be negative" in err
    code, _, err = cli("sleep", ["abc"])
    assert code == EXIT_ERROR and "invalid float" in err


def test_test_command(cli, data_dir, workdir) -> None:
    write_path = f"{workdir}/f.txt"
    with open(write_path, "w", encoding="utf-8") as handle:
        handle.write("x")
    exec_path = f"{workdir}/run.sh"
    with open(exec_path, "w", encoding="utf-8") as handle:
        handle.write("#!/bin/sh\n")
    os.chmod(exec_path, 0o755)
    good = [
        ["-e", write_path],
        ["-f", write_path],
        ["-d", workdir],
        ["-L", f"{data_dir}/notes-link"],
        ["-h", f"{data_dir}/notes-link"],
        ["-r", write_path],
        ["-w", write_path],
        ["-x", exec_path],
        ["-s", write_path],
        ["-z", ""],
        ["-n", "abc"],
        ["abc", "=", "abc"],
        ["abc", "==", "abc"],
        ["abc", "!=", "def"],
        ["a", "<", "b"],
        ["b", ">", "a"],
        ["2", "-eq", "2"],
        ["2", "-ne", "3"],
        ["2", "-lt", "3"],
        ["2", "-le", "2"],
        ["3", "-gt", "2"],
        ["3", "-ge", "3"],
        ["!", "-f", f"{workdir}/missing"],
        ["(", "-f", write_path, ")", "-a", "-d", workdir],
        ["-f", write_path, "--and", "-d", workdir],
        ["-f", f"{workdir}/missing", "-o", "-f", write_path],
        ["-f", f"{workdir}/missing", "--or", "-f", write_path],
        ["--quiet", "-f", write_path],
        ["--recursive", "-f", write_path],
        ["--ignore-case", "-f", write_path],
        ["--reverse", "-f", write_path],
        ["--human", "-f", write_path],
        ["--force", "-f", write_path],
        ["--interactive", "-f", write_path],
        ["nonempty"],
    ]
    for tokens in good:
        code, out, err = cli("test", tokens)
        assert code == EXIT_SUCCESS, (tokens, code, err)
        assert out == ""
    bad = [
        ["-f", f"{workdir}/missing"],
        ["-d", write_path],
        ["-z", "abc"],
        ["abc", "=", "def"],
        ["abc", "==", "def"],
        ["-f", write_path, "--and", "-d", write_path],
        ["-f", f"{workdir}/missing", "--or", "-d", write_path],
        ["notempty", "!=", "notempty", "-a", "abc", "=", "def"],
        ["2", "-gt", "5"],
        ["-s", f"{workdir}/missing"],
        [""],
    ]
    for tokens in bad:
        code, _, _ = cli("test", tokens)
        assert code == EXIT_FAILURE, (tokens, code)
    code, _, err = cli("test")
    assert code == EXIT_ERROR and "missing test expression" in err
    code, _, err = cli("test", ["-z"])
    assert code == EXIT_ERROR and "incomplete test expression" in err
    code, _, err = cli("test", ["(", "-f", write_path])
    assert code == EXIT_ERROR and "incomplete" in err or "missing" in err
    code, _, err = cli("test", ["1", "-eq", "abc"])
    assert code == EXIT_ERROR and "non-numeric" in err
    code, _, err = cli("test", ["1", "-foo", "2"])
    assert code == EXIT_ERROR and "unexpected token" in err
    code, _, err = cli("test", ["abc", "=", "-f", write_path])
    assert code == EXIT_ERROR and "expected a value after =" in err
    code, _, err = cli("test", ["(", "-f", write_path, "x"])
    assert code == EXIT_ERROR and "missing closing parenthesis" in err
    code, out, _ = cli("test", ["--help"])
    assert code == EXIT_SUCCESS and "test —" in out
    code, out, _ = cli("test", ["--version"])
    assert code == EXIT_SUCCESS and "test " in out


def test_test_helpers_unknown_operator() -> None:
    with pytest.raises(utils.DataError, match="unknown operator"):
        test_module._unary("--bogus", "x")
    with pytest.raises(utils.DataError, match="unknown operator"):
        test_module._compare("--bogus", "1", "2")
