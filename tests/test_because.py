"""Tests for the shared --because pipeline-annotation flag."""

from __future__ import annotations

import json
import os
from typing import Any

import pytest

from massuni import utils
from massuni.utils import EXIT_ERROR, EXIT_FAILURE, EXIT_SUCCESS
from test_shared_options import PARSER_TOOLS, scenario


def wire(rows: list[dict[str, Any]]) -> str:
    return "#table\n" + json.dumps(rows) + "\n"


@pytest.mark.parametrize("tool", PARSER_TOOLS)
def test_because_accepted_by_parser_tools(
    tool, cli, workdir: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = os.path.join(workdir, "scenario")
    os.makedirs(directory)
    args, stdin, expected = scenario(tool, directory, monkeypatch)
    code, _out, err = cli(
        tool, ["--because", "pipeline annotation", *args], stdin=stdin
    )
    assert "unrecognized arguments" not in err
    assert code == expected, (tool, code, err)


def test_because_ignored_in_output(cli, scalar) -> None:
    code, out, err = cli("echo", ["--because", "note", "hello", "world"])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == "hello world"
    code, out, err = cli("echo", ["hello", "world", "--because=note"])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == "hello world"


def test_because_with_test_command(cli, workdir: str) -> None:
    path = os.path.join(workdir, "f.txt")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("x")
    assert cli("test", ["--because", "checking exists", "-f", path])[0] == EXIT_SUCCESS
    assert cli("test", ["-f", path, "--because=after expression"])[0] == EXIT_SUCCESS
    assert cli("test", ["--because", "--help", "-f", path])[0] == EXIT_SUCCESS
    assert (
        cli("test", ["--because", "checking missing", "-f", path + ".no"])[0]
        == EXIT_FAILURE
    )
    code, _out, err = cli("test", ["--because"])
    assert code == EXIT_ERROR and "--because requires an argument" in err


def test_because_with_to_and_from_dispatch(cli, table) -> None:
    code, out, err = cli(
        "to", ["--because", "serialize", "json"], stdin='#scalar\n"hi"\n'
    )
    assert code == EXIT_SUCCESS and err == "" and '"hi"' in out
    code, out, err = cli(
        "to", ["json", "--because=after format"], stdin='#scalar\n"hi"\n'
    )
    assert code == EXIT_SUCCESS and err == "" and '"hi"' in out
    code, out, err = cli("to", ["--because=eq", "csv"], stdin='#table\n[{"a":1}]\n')
    assert code == EXIT_SUCCESS and err == "" and out.splitlines() == ["a", "1"]

    code, out, err = cli("from", ["--because", "parse", "json"], stdin='[{"a": 1}]')
    assert code == EXIT_SUCCESS and err == "" and table(out) == [{"a": 1}]
    code, out, err = cli("from", ["json", "--because=after format"], stdin='[{"a": 1}]')
    assert code == EXIT_SUCCESS and err == "" and table(out) == [{"a": 1}]
    code, _out, err = cli("from", ["--because"])
    assert code == EXIT_ERROR and "--because requires an argument" in err


def test_strip_because_helper() -> None:
    assert utils.strip_because(["--because", "why", "head", "10"]) == ["head", "10"]
    assert utils.strip_because(["head", "--because=why", "10"]) == ["head", "10"]
    assert utils.strip_because(["head", "10"]) == ["head", "10"]
    with pytest.raises(utils.DataError, match="--because requires an argument"):
        utils.strip_because(["head", "--because"])


def test_because_in_pipeline_example(cli, table) -> None:
    rows = [{"n": value} for value in range(1, 16)]
    code, head_out, err = cli(
        "head",
        ["10", "--because", "trying to get rows 7-10"],
        stdin=wire(rows),
    )
    assert code == EXIT_SUCCESS and err == ""
    code, out, err = cli(
        "tail",
        ["3", "--because", "tail of head gives the answer"],
        stdin=head_out,
    )
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows[7:10]


def test_because_documented_in_help(cli) -> None:
    code, out, err = cli("head", ["--help"])
    assert code == EXIT_SUCCESS and err == "" and "--because" in out
