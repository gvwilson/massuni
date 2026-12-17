"""Pipeline tests: every tool's output can feed another tool's stdin."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest

from massuni.utils import EXIT_ERROR, EXIT_FAILURE, EXIT_SUCCESS
from test_shared_options import PARSER_TOOLS, scenario

PACKAGE_DIR = Path(__file__).resolve().parent.parent / "massuni"
SERIALIZERS = {"to-csv", "to-json", "to-plain", "to-table"}
TYPED_TOOLS = [tool for tool in PARSER_TOOLS if tool not in SERIALIZERS]
CONSUMERS = [
    "schema",
    "select",
    "filter",
    "sort",
    "unique",
    "group",
    "join",
    "count",
    "sum",
    "mean",
    "min",
    "max",
    "map",
    "head",
    "tail",
    "replace",
    "flatten",
    "to-csv",
    "to-json",
    "to-plain",
    "to-table",
    "from-json",
    "from-csv",
]
NON_CONSUMERS = [tool for tool in PARSER_TOOLS if tool not in CONSUMERS]


def pipe(
    cli, steps: list[tuple[str, list[str]]], stdin: str = ""
) -> list[tuple[int, str, str]]:
    """Run steps feeding each tool's stdout into the next tool's stdin."""
    results: list[tuple[int, str, str]] = []
    data = stdin
    for name, args in steps:
        code, out, err = cli(name, args, stdin=data)
        results.append((code, out, err))
        data = out
    return results


def setup(tool: str, directory: Path, monkeypatch: pytest.MonkeyPatch):
    directory.mkdir(parents=True, exist_ok=True)
    return scenario(tool, str(directory), monkeypatch)


def test_tool_categories_cover_every_parser_tool() -> None:
    assert set(TYPED_TOOLS) | SERIALIZERS == set(PARSER_TOOLS)
    assert set(CONSUMERS) | set(NON_CONSUMERS) == set(PARSER_TOOLS)
    assert not set(CONSUMERS) & set(NON_CONSUMERS)
    assert len(set(PARSER_TOOLS) | {"to", "from", "test"}) == 71


@pytest.mark.parametrize("tool", TYPED_TOOLS)
def test_tool_output_pipes_into_to_json(
    tool: str, cli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args, stdin, expected = setup(tool, tmp_path / "scenario", monkeypatch)
    code, out, err = cli(tool, args, stdin=stdin)
    assert code == expected, (tool, code, err)
    assert out == "" or out.startswith(("#table\n", "#scalar\n")), (tool, out[:80])
    code, down_out, down_err = cli("to-json", stdin=out)
    assert code == EXIT_SUCCESS and down_err == "", (tool, down_err)
    json.loads(down_out)


@pytest.mark.parametrize("tool", CONSUMERS)
def test_consumer_reads_upstream_output(
    tool: str,
    cli,
    table,
    scalar,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if tool == "from-json":
        results = pipe(cli, [("seq", ["2"]), ("to-json", []), ("from-json", [])])
        assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
        assert table(results[-1][1]) == [{"value": 1}, {"value": 2}]
        return
    if tool == "from-csv":
        results = pipe(cli, [("seq", ["2"]), ("to-csv", []), ("from-csv", [])])
        assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
        assert table(results[-1][1]) == [{"value": "1"}, {"value": "2"}]
        return

    directory = tmp_path / "scenario"
    directory.mkdir()
    args, stdin, expected = scenario(tool, str(directory), monkeypatch)
    assert stdin.startswith("#table\n"), (tool, stdin[:40])
    raw_json = stdin.partition("\n")[2]
    results = pipe(cli, [("from-json", []), (tool, args)], stdin=raw_json)
    assert results[0][0] == EXIT_SUCCESS, (tool, results[0])
    code, out, err = results[-1]
    assert code == expected and err == "", (tool, code, err)
    assert out != "", tool
    if tool not in SERIALIZERS:
        assert out.startswith(("#table\n", "#scalar\n")), (tool, out[:80])


@pytest.mark.parametrize("tool", NON_CONSUMERS)
def test_non_consumer_ignores_piped_stdin(
    tool: str, cli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = tmp_path / "scenario"
    directory.mkdir()
    args, stdin, expected = scenario(tool, str(directory), monkeypatch)
    upstream_code, upstream_out, _ = cli("seq", ["2"])
    assert upstream_code == EXIT_SUCCESS
    code, out, err = cli(tool, args, stdin=upstream_out)
    assert code == expected and err == "", (tool, code, err)
    assert out == "" or out.startswith(("#table\n", "#scalar\n")), (tool, out[:80])


def test_serializer_outputs_pipe_onward(cli, table) -> None:
    raw = json.dumps([{"name": "alpha", "n": 1}, {"name": "beta", "n": 2}])

    results = pipe(
        cli,
        [("from-json", []), ("to-json", []), ("from-json", [])],
        stdin=raw,
    )
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
    assert table(results[-1][1]) == [
        {"name": "alpha", "n": 1},
        {"name": "beta", "n": 2},
    ]

    results = pipe(
        cli,
        [("from-json", []), ("to-csv", []), ("from-csv", [])],
        stdin=raw,
    )
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
    assert table(results[-1][1]) == [
        {"name": "alpha", "n": "1"},
        {"name": "beta", "n": "2"},
    ]

    results = pipe(
        cli,
        [
            ("from-json", []),
            ("to-plain", ["--field", "name"]),
            ("search", ["alpha", "-"]),
        ],
        stdin=raw,
    )
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
    assert table(results[-1][1])[0]["text"] == "alpha"

    results = pipe(
        cli,
        [("from-json", []), ("to-table", []), ("search", ["alpha", "-"])],
        stdin=raw,
    )
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
    assert any("alpha" in row["text"] for row in table(results[-1][1]))


def test_dispatch_tools_in_pipelines(cli, scalar, table) -> None:
    results = pipe(
        cli,
        [("seq", ["3"]), ("to", ["json"]), ("from", ["json"]), ("sum", ["value"])],
    )
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 4
    assert scalar(results[-1][1]) == 6

    results = pipe(
        cli, [("seq", ["2"]), ("to", ["csv"]), ("from", ["csv"]), ("count", [])]
    )
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 4
    assert scalar(results[-1][1]) == 2

    results = pipe(cli, [("seq", ["2"]), ("to", ["plain"]), ("search", ["2", "-"])])
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
    assert table(results[-1][1])[0]["text"] == "2"

    results = pipe(cli, [("seq", ["2"]), ("to", ["table"])])
    assert results[-1][0] == EXIT_SUCCESS
    assert "value" in results[-1][1]


def test_test_tool_in_pipeline(cli, tmp_path: Path) -> None:
    target = tmp_path / "present.txt"
    target.write_text("x", encoding="utf-8")
    results = pipe(
        cli, [("seq", ["2"]), ("test", ["-f", str(target)]), ("to-json", [])]
    )
    assert [r[0] for r in results] == [EXIT_SUCCESS] * 3
    assert json.loads(results[-1][1]) == []

    results = pipe(cli, [("test", ["-f", str(tmp_path / "missing")]), ("to-json", [])])
    assert results[0][0] == EXIT_FAILURE
    assert results[1][0] == EXIT_SUCCESS
    assert json.loads(results[-1][1]) == []


def test_pipe_type_mismatch_is_an_error(cli) -> None:
    code, text_table, _ = cli("to-table", stdin='#table\n[{"a":1}]\n')
    assert code == EXIT_SUCCESS
    code, _, err = cli("to-json", stdin=text_table)
    assert code == EXIT_ERROR and "input is not typed data" in err


def run_real_pipe(steps: list[tuple[str, list[str]]]) -> str:
    procs: list[subprocess.Popen[bytes]] = []
    previous_stdout = None
    for tool, args in steps:
        module = "from_cmd" if tool == "from" else tool.replace("-", "_")
        proc = subprocess.Popen(
            [sys.executable, "-m", f"massuni.{module}", *args],
            stdin=previous_stdout
            if previous_stdout is not None
            else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(PACKAGE_DIR.parent),
        )
        if previous_stdout is not None:
            previous_stdout.close()
        procs.append(proc)
        previous_stdout = proc.stdout
    out, err = procs[-1].communicate(timeout=30)
    assert procs[-1].returncode == EXIT_SUCCESS, err
    for proc in procs[:-1]:
        proc.wait(timeout=30)
        stderr_pipe = cast(Any, proc.stderr)
        stderr = stderr_pipe.read()
        stderr_pipe.close()
        assert proc.returncode == EXIT_SUCCESS, stderr
    return out.decode("utf-8")


def test_real_os_pipe_chain() -> None:
    output = run_real_pipe(
        [
            ("seq", ["5"]),
            ("filter", ["value", ">", "2"]),
            ("sum", ["value"]),
            ("to-json", []),
        ]
    )
    assert output.strip() == "12"
