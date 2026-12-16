"""Tests for schema inference and --schema across commands."""

from __future__ import annotations

import json
import os
from typing import Any

import pytest

from massuni import utils
from massuni.utils import EXIT_ERROR, EXIT_SUCCESS


def wire(rows: list[dict[str, Any]]) -> str:
    return "#table\n" + json.dumps(rows) + "\n"


def fields(rows: list[dict[str, object]]) -> list[tuple[object, object]]:
    return [(row["field"], row["type"]) for row in rows]


def test_infer_schema_types() -> None:
    rows = [
        {"name": "a", "count": 1, "ratio": 1.5, "ok": True},
        {"name": "b", "count": 2.0, "ratio": None, "ok": False},
        {"name": "c", "count": 3, "ratio": 2.5, "ok": None},
        {"name": "d", "count": 4, "ratio": 3.5, "ok": True, "extra": [1, 2]},
    ]
    schema = utils.infer_schema(rows)
    assert fields(schema) == [
        ("name", "string"),
        ("count", "number"),
        ("ratio", "number"),
        ("ok", "boolean"),
        ("extra", "list"),
    ]
    assert all(set(row) == {"field", "type", "description"} for row in schema)
    assert all(row["description"] == "" for row in schema)


def test_infer_schema_edge_cases() -> None:
    assert utils.infer_schema([]) == []
    assert fields(utils.infer_schema([{"a": None}, {"a": None}])) == [("a", "null")]
    mixed = utils.infer_schema([{"a": 1}, {"a": "x"}])
    assert fields(mixed) == [("a", "mixed")]
    assert fields(utils.infer_schema([{"a": {"k": 1}}])) == [("a", "object")]
    assert utils.infer_schema(42) == [
        {"field": None, "type": "integer", "description": "scalar"}
    ]
    assert utils.infer_schema("hello") == [
        {"field": None, "type": "string", "description": "scalar"}
    ]
    assert utils.infer_schema(None) == [
        {"field": None, "type": "null", "description": "scalar"}
    ]


def test_schema_command(cli, table) -> None:
    rows = [{"name": "a", "size": 1}, {"name": "b", "size": 2}]
    code, out, err = cli("schema", stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"field": "name", "type": "string", "description": ""},
        {"field": "size", "type": "integer", "description": ""},
    ]
    code, out, _ = cli("schema", stdin="#scalar\n42\n")
    assert code == EXIT_SUCCESS
    assert table(out) == [{"field": None, "type": "integer", "description": "scalar"}]
    code, out, _ = cli("schema", stdin="")
    assert code == EXIT_SUCCESS and table(out) == []
    code, out, err = cli("schema", ["--schema"])
    assert code == EXIT_SUCCESS and err == ""
    assert fields(table(out)) == [
        ("field", "string"),
        ("type", "string"),
        ("description", "string"),
    ]


def test_schema_command_after_pipeline(cli, table) -> None:
    rows = [{"name": "b", "score": 2}, {"name": "a", "score": 1}]
    code, typed, err = cli("sort", ["score"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    code, out, err = cli("schema", stdin=typed)
    assert code == EXIT_SUCCESS and err == ""
    assert fields(table(out)) == [("name", "string"), ("score", "integer")]


@pytest.mark.parametrize(
    "tool,expected",
    [
        ("copy", [("path", "path")]),
        ("move", [("path", "path")]),
        ("remove", [("path", "path")]),
        ("compress", [("path", "path")]),
        ("expand", [("path", "path")]),
        ("create", [("path", "path"), ("type", "string")]),
        (
            "link",
            [("path", "path"), ("target", "path"), ("type", "string")],
        ),
        (
            "permit",
            [
                ("path", "path"),
                ("mode", "string"),
                ("owner", "string"),
                ("group", "string"),
            ],
        ),
        (
            "signal",
            [("pid", "integer"), ("name", "string"), ("signal", "string")],
        ),
        (
            "which",
            [("name", "string"), ("path", "path")],
        ),
        (
            "lookup",
            [("name", "string"), ("type", "string"), ("value", "string")],
        ),
        (
            "reach",
            [("host", "string"), ("reachable", "boolean"), ("latency", "number")],
        ),
        (
            "trace",
            [
                ("hop", "integer"),
                ("host", "string"),
                ("address", "string"),
                ("times", "list"),
            ],
        ),
        ("seq", [("value", "number")]),
    ],
)
def test_fixed_action_schemas(tool, expected, cli, table) -> None:
    code, out, err = cli(tool, ["--schema"])
    assert code == EXIT_SUCCESS and err == "", (tool, err)
    assert fields(table(out)) == expected


def test_scalar_schemas(cli, table) -> None:
    for tool, expected_type in (
        ("go", "string"),
        ("calc", "number"),
        ("expr", "any"),
        ("echo", "string"),
    ):
        code, out, err = cli(tool, ["--schema"])
        assert code == EXIT_SUCCESS and err == "", (tool, err)
        rows = table(out)
        assert rows[0]["field"] is None
        assert rows[0]["type"] == expected_type
        assert rows[0]["description"]


def test_mode_dependent_schemas(cli, table) -> None:
    code, out, _ = cli("archive", ["--create", "--schema"])
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [("path", "path"), ("entries", "integer")]
    code, out, _ = cli("archive", ["--extract", "--schema"])
    assert code == EXIT_SUCCESS and fields(table(out)) == [("path", "path")]
    code, out, _ = cli("archive", ["--list", "--schema"])
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [
        ("name", "string"),
        ("size", "bytes"),
        ("type", "string"),
    ]
    code, _, err = cli("archive", ["--schema"])
    assert code == EXIT_ERROR and "choose one" in err

    code, out, _ = cli("fetch", ["--schema"])
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [(None, "string")]
    code, out, _ = cli("fetch", ["--metadata", "--schema"])
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [
        ("url", "string"),
        ("status", "integer"),
        ("content_type", "string"),
        ("size", "bytes"),
        ("path", "path"),
    ]

    code, out, _ = cli("help", ["--schema"])
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [("tool", "string"), ("description", "string")]
    code, out, _ = cli("help", ["list", "--schema"])
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [(None, "string")]


def test_fixed_schemas_have_no_side_effects(cli, workdir) -> None:
    missing = os.path.join(workdir, "missing")
    for tool, args in (
        ("copy", ["--schema", missing, os.path.join(workdir, "dest")]),
        ("move", ["--schema", missing, os.path.join(workdir, "dest")]),
        ("remove", ["--schema", missing]),
        ("compress", ["--schema", missing]),
        ("expand", ["--schema", missing]),
        ("create", ["--schema", os.path.join(workdir, "new")]),
        ("link", ["--schema", missing, os.path.join(workdir, "newlink")]),
        ("permit", ["--schema", missing, "--mode", "600"]),
        ("signal", ["--schema", "999999"]),
    ):
        code, out, err = cli(tool, args)
        assert code == EXIT_SUCCESS and err == "", (tool, err)
        assert out.startswith("#table\n")
    assert os.listdir(workdir) == []


def test_transformer_schemas(cli, table, workdir) -> None:
    rows = [
        {"id": 1, "name": "alice", "score": 10, "tags": ["a", "b"]},
        {"id": 2, "name": "bob", "score": 20, "tags": ["c"]},
    ]
    assert fields(table(cli("sort", ["score", "--schema"], stdin=wire(rows))[1])) == [
        ("id", "integer"),
        ("name", "string"),
        ("score", "integer"),
        ("tags", "list"),
    ]
    assert fields(table(cli("select", ["name", "--schema"], stdin=wire(rows))[1])) == [
        ("name", "string")
    ]
    assert fields(
        table(cli("filter", ["score > 15", "--schema"], stdin=wire(rows))[1])
    ) == [("id", "integer"), ("name", "string"), ("score", "integer"), ("tags", "list")]
    assert fields(table(cli("unique", ["name", "--schema"], stdin=wire(rows))[1])) == [
        ("id", "integer"),
        ("name", "string"),
        ("score", "integer"),
        ("tags", "list"),
    ]
    assert fields(table(cli("group", ["name", "--schema"], stdin=wire(rows))[1])) == [
        ("name", "string"),
        ("count", "integer"),
        ("rows", "list"),
    ]
    assert fields(table(cli("count", ["name", "--schema"], stdin=wire(rows))[1])) == [
        ("value", "string"),
        ("count", "integer"),
    ]
    assert fields(table(cli("count", ["--schema"], stdin=wire(rows))[1])) == [
        (None, "integer")
    ]
    assert fields(
        table(cli("map", ["double = score * 2", "--schema"], stdin=wire(rows))[1])
    ) == [
        ("id", "integer"),
        ("name", "string"),
        ("score", "integer"),
        ("tags", "list"),
        ("double", "integer"),
    ]
    assert fields(table(cli("flatten", ["tags", "--schema"], stdin=wire(rows))[1])) == [
        ("id", "integer"),
        ("name", "string"),
        ("score", "integer"),
        ("tags", "string"),
    ]
    assert fields(table(cli("sum", ["score", "--schema"], stdin=wire(rows))[1])) == [
        (None, "integer")
    ]
    assert fields(table(cli("mean", ["score", "--schema"], stdin=wire(rows))[1])) == [
        (None, "number")
    ]
    assert fields(table(cli("min", ["score", "--schema"], stdin=wire(rows))[1])) == [
        (None, "integer")
    ]
    assert fields(table(cli("max", ["score", "--schema"], stdin=wire(rows))[1])) == [
        (None, "integer")
    ]
    for args in (["1", "--schema"], ["5", "--schema"]):
        tool = "head" if args[0] == "1" else "tail"
        code, out, _ = cli(tool, args, stdin=wire(rows))
        assert code == EXIT_SUCCESS
        assert fields(table(out)) == [
            ("id", "integer"),
            ("name", "string"),
            ("score", "integer"),
            ("tags", "list"),
        ]
    code, out, _ = cli("replace", ["a", "z", "--schema"], stdin=wire(rows))
    assert code == EXIT_SUCCESS
    assert fields(table(out))[1] == ("name", "string")

    right = os.path.join(workdir, "right.json")
    with open(right, "w", encoding="utf-8") as handle:
        json.dump([{"id": 1, "score": 99, "name": "right"}], handle)
    code, out, _ = cli("join", [right, "--on", "id", "--schema"], stdin=wire(rows))
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [
        ("id", "integer"),
        ("name", "string"),
        ("score", "integer"),
        ("tags", "list"),
        ("score_right", "integer"),
        ("name_right", "string"),
    ]

    code, out, _ = cli("from-json", ["--schema"], stdin='[{"a": 1, "b": "x"}]')
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [("a", "integer"), ("b", "string")]
    code, out, _ = cli("from-csv", ["--schema"], stdin="a,b\n1,x\n")
    assert code == EXIT_SUCCESS
    assert fields(table(out)) == [("a", "string"), ("b", "string")]
    code, out, _ = cli("sort", ["x", "--schema"], stdin="#table\n[]\n")
    assert code == EXIT_SUCCESS and table(out) == []
