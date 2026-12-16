"""Tests for table transformer commands."""

from __future__ import annotations

import json
from typing import Any

import pytest

from massuni.utils import EXIT_ERROR, EXIT_SUCCESS


def wire(rows: list[dict[str, Any]]) -> str:
    return "#table\n" + json.dumps(rows) + "\n"


ROWS = [
    {"name": "Bob", "score": 90, "team": "red"},
    {"name": "alice", "score": 120, "team": "blue"},
    {"name": "Bob", "score": 90, "team": "red"},
]


def test_select(cli, table) -> None:
    code, out, _ = cli("select", ["name,score"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS
    rows = table(out)
    assert rows[0] == {"name": "Bob", "score": 90}
    assert list(rows[0]) == ["name", "score"]
    code, out, _ = cli("select", ["team", "name"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and list(table(out)[0]) == ["team", "name"]
    code, _, err = cli("select", ["missing"], stdin=wire(ROWS))
    assert code == EXIT_ERROR and "no such field" in err


def test_filter(cli, table) -> None:
    code, out, _ = cli("filter", ["score > 100"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and [r["name"] for r in table(out)] == ["alice"]
    code, out, _ = cli("filter", ["name == 'Bob' and score == 90"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    code, out, _ = cli("filter", ["name == 'bob'", "--ignore-case"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    code, out, _ = cli("filter", ["not (score < 100)"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli("filter", ["--reverse", "score > 0"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and table(out)[0]["name"] == "Bob"
    code, _, err = cli("filter", ["score >"], stdin=wire(ROWS))
    assert code == EXIT_ERROR and "filter:" in err


def test_sort(cli, table) -> None:
    code, out, _ = cli("sort", ["name"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and [r["name"] for r in table(out)] == [
        "Bob",
        "Bob",
        "alice",
    ]
    code, out, _ = cli("sort", ["score", "--numeric"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and table(out)[0]["score"] == 90
    code, out, _ = cli("sort", ["score", "--numeric", "--reverse"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and table(out)[0]["score"] == 120
    code, out, _ = cli("sort", ["name", "--ignore-case"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and table(out)[0]["name"] == "alice"
    rows = [{"a": 2, "b": 2}, {"a": 2, "b": 1}, {"a": 1, "b": 3}]
    code, out, _ = cli("sort", ["a", "b", "--numeric"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and [r["b"] for r in table(out)] == [3, 1, 2]
    rows = [{"v": "not-a-number"}, {"v": 2}, {"v": 1}]
    code, out, _ = cli("sort", ["v", "--numeric"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out)[-1]["v"] == "not-a-number"
    code, _, err = cli("sort", ["missing"], stdin=wire(ROWS))
    assert code == EXIT_ERROR and "no such field" in err


def test_unique(cli, table) -> None:
    code, out, _ = cli("unique", ["name"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and [r["name"] for r in table(out)] == ["Bob", "alice"]
    code, out, _ = cli("unique", stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    rows = [{"name": "Bob"}, {"name": "bob"}]
    code, out, _ = cli("unique", ["name", "--ignore-case"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli("unique", ["name", "--reverse"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and [r["name"] for r in table(out)] == ["alice", "Bob"]
    code, _, err = cli("unique", ["missing"], stdin=wire(ROWS))
    assert code == EXIT_ERROR and "no such field" in err


def test_group(cli, table) -> None:
    code, out, _ = cli("group", ["team"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS
    groups = table(out)
    assert groups[0]["team"] == "red"
    assert groups[0]["count"] == 2
    assert len(groups[0]["rows"]) == 2
    code, out, _ = cli("group", ["--reverse", "team"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and table(out)[0]["team"] == "blue"
    rows = [{"team": "RED"}, {"team": "red"}]
    code, out, _ = cli("group", ["team", "--ignore-case"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out)[0]["count"] == 2
    code, _, err = cli("group", ["missing"], stdin=wire(ROWS))
    assert code == EXIT_ERROR and "no such field" in err


def test_count(cli, table, scalar) -> None:
    code, out, _ = cli("count", stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and scalar(out) == 3
    code, out, _ = cli("count", ["team"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS
    rows = table(out)
    assert rows[0] == {"value": "red", "count": 2}
    assert rows[1] == {"value": "blue", "count": 1}
    code, out, _ = cli("count", ["team", "--reverse"], stdin=wire(ROWS))
    assert code == EXIT_SUCCESS and table(out)[0]["value"] == "blue"
    rows = [{"v": "A"}, {"v": "a"}]
    code, out, _ = cli("count", ["v", "--ignore-case"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == [{"value": "A", "count": 2}]
    code, _, err = cli("count", ["missing"], stdin=wire(ROWS))
    assert code == EXIT_ERROR and "no such field" in err


def test_aggregates(cli, scalar) -> None:
    rows = [{"n": 1}, {"n": 2}, {"n": "3"}, {"n": ""}, {"n": None}]
    code, out, _ = cli("sum", ["n"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and scalar(out) == 6
    code, out, _ = cli("mean", ["n"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and scalar(out) == 2.0
    code, out, _ = cli("min", ["n"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and scalar(out) == 1
    code, out, _ = cli("max", ["n"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and scalar(out) == 3
    code, out, _ = cli("sum", ["n"], stdin=wire([]))
    assert code == EXIT_SUCCESS and scalar(out) == 0
    code, out, _ = cli("mean", ["n"], stdin=wire([]))
    assert code == EXIT_SUCCESS and scalar(out) is None
    code, out, _ = cli("min", ["n"], stdin=wire([]))
    assert code == EXIT_SUCCESS and scalar(out) is None
    code, out, _ = cli("max", ["n"], stdin=wire([]))
    assert code == EXIT_SUCCESS and scalar(out) is None
    for command in ("sum", "mean", "min", "max"):
        code, _, err = cli(command, ["missing"], stdin=wire(rows))
        assert code == EXIT_ERROR and "no such field" in err
        code, _, err = cli(command, ["n"], stdin=wire([{"n": "bad"}]))
        assert code == EXIT_ERROR and "non-numeric" in err


def test_map(cli, table) -> None:
    code, out, _ = cli("map", ["double = score * 2"], stdin=wire([{"score": 5}]))
    assert code == EXIT_SUCCESS and table(out)[0]["double"] == 10
    code, out, _ = cli(
        "map", ["--as", "label", "name + '!'"], stdin=wire([{"name": "Bob"}])
    )
    assert code == EXIT_SUCCESS and table(out)[0]["label"] == "Bob!"
    code, out, _ = cli(
        "map", ["--ignore-case", "same = name == 'bob'"], stdin=wire([{"name": "Bob"}])
    )
    assert code == EXIT_SUCCESS and table(out)[0]["same"] is True
    code, out, _ = cli("map", ["--reverse", "x = 1"], stdin=wire([{"a": 1}, {"a": 2}]))
    assert code == EXIT_SUCCESS and table(out)[0]["a"] == 2
    code, _, err = cli("map", ["score"], stdin=wire([{"score": 1}]))
    assert code == EXIT_ERROR and "needs 'field = expression'" in err
    code, _, err = cli("map", ["x = nope +"], stdin=wire([{"nope": 1}]))
    assert code == EXIT_ERROR and "map:" in err


def test_head_and_tail(cli, table) -> None:
    rows = [{"n": i} for i in range(15)]
    code, out, _ = cli("head", ["3"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and [r["n"] for r in table(out)] == [0, 1, 2]
    code, out, _ = cli("head", stdin=wire(rows))
    assert code == EXIT_SUCCESS and len(table(out)) == 10
    code, out, _ = cli("head", ["--reverse", "3"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and [r["n"] for r in table(out)] == [2, 1, 0]
    code, out, _ = cli("tail", ["2"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and [r["n"] for r in table(out)] == [13, 14]
    code, out, _ = cli("tail", ["0"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == []
    code, out, _ = cli("tail", ["--reverse", "2"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and [r["n"] for r in table(out)] == [14, 13]
    code, _, err = cli("head", ["-1"], stdin=wire(rows))
    assert code == EXIT_ERROR and "negative" in err
    code, _, err = cli("tail", ["-1"], stdin=wire(rows))
    assert code == EXIT_ERROR and "negative" in err


def test_replace(cli, table) -> None:
    rows = [{"name": "a.py", "note": "a.py too"}]
    code, out, _ = cli(
        "replace", [r"\.py$", ".ipynb", "--field", "name"], stdin=wire(rows)
    )
    assert code == EXIT_SUCCESS
    result = table(out)[0]
    assert result["name"] == "a.ipynb" and result["note"] == "a.py too"
    code, out, _ = cli("replace", ["a", "z"], stdin=wire([{"a": "a", "b": "a"}]))
    assert code == EXIT_SUCCESS and table(out) == [{"a": "z", "b": "z"}]
    code, out, _ = cli(
        "replace", ["--ignore-case", "bob", "alice"], stdin=wire([{"name": "Bob"}])
    )
    assert code == EXIT_SUCCESS and table(out)[0]["name"] == "alice"
    code, out, _ = cli("replace", ["(a)", r"\1\1"], stdin=wire([{"x": "a"}]))
    assert code == EXIT_SUCCESS and table(out)[0]["x"] == "aa"
    code, _, err = cli("replace", ["(", "x"], stdin=wire(rows))
    assert code == EXIT_ERROR and "invalid pattern" in err
    code, _, err = cli("replace", ["a", "b", "--field", "missing"], stdin=wire(rows))
    assert code == EXIT_ERROR and "no such field" in err


def test_flatten(cli, table) -> None:
    data = {"items": [{"id": 1}, {"id": 2}], "total": 2}
    code, out, _ = cli("flatten", stdin="#scalar\n" + json.dumps(data) + "\n")
    assert code == EXIT_SUCCESS and table(out) == [
        {"total": 2, "id": 1},
        {"total": 2, "id": 2},
    ]
    rows = [{"name": "x", "tags": ["a", "b"]}]
    code, out, _ = cli("flatten", ["tags"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == [
        {"name": "x", "tags": "a"},
        {"name": "x", "tags": "b"},
    ]
    rows = [{"meta": {"a": 1, "b": 2}}]
    code, out, _ = cli("flatten", stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == [{"meta.a": 1, "meta.b": 2}]
    code, out, _ = cli("flatten", stdin="#scalar\n[1, 2]\n")
    assert code == EXIT_SUCCESS and table(out) == [{"value": 1}, {"value": 2}]
    code, out, _ = cli("flatten", stdin=wire([{"a": 1}]))
    assert code == EXIT_SUCCESS and table(out) == [{"a": 1}]
    code, _, err = cli("flatten", ["missing"], stdin=wire([{"a": 1}]))
    assert code == EXIT_ERROR and "no such field" in err
    code, _, err = cli("flatten", stdin="#scalar\n5\n")
    assert code == EXIT_ERROR and "flatten expects" in err


def test_join(cli, table, workdir) -> None:
    with open(f"{workdir}/right.json", "w", encoding="utf-8") as handle:
        json.dump(
            [{"id": 1, "score": 9, "name": "right-a"}, {"id": 3, "score": 5}], handle
        )
    left = [{"id": 1, "name": "left-a"}, {"id": 2, "name": "left-b"}]
    code, out, _ = cli(
        "join", [f"{workdir}/right.json", "--on", "id"], stdin=wire(left)
    )
    assert code == EXIT_SUCCESS
    assert table(out) == [
        {"id": 1, "name": "left-a", "score": 9, "name_right": "right-a"}
    ]
    with open(f"{workdir}/right.csv", "w", encoding="utf-8") as handle:
        handle.write("id,note\n1,first\n")
    code, out, _ = cli(
        "join", [f"{workdir}/right.csv", "--on", "id"], stdin=wire([{"id": "1"}])
    )
    assert code == EXIT_SUCCESS and table(out)[0]["note"] == "first"
    code, out, _ = cli(
        "join", ["--reverse", "--on", "id", f"{workdir}/right.json"], stdin=wire(left)
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    rows = [{"id": "A"}]
    with open(f"{workdir}/case.json", "w", encoding="utf-8") as handle:
        json.dump([{"id": "a", "v": 1}], handle)
    code, out, _ = cli(
        "join",
        ["--ignore-case", "--on", "id", f"{workdir}/case.json"],
        stdin=wire(rows),
    )
    assert code == EXIT_SUCCESS and table(out)[0]["v"] == 1
    code, _, err = cli(
        "join", ["--on", "id", f"{workdir}/right.json"], stdin=wire([{"x": 1}])
    )
    assert code == EXIT_ERROR and "left table" in err
    code, _, err = cli(
        "join",
        ["--on", "missing", f"{workdir}/right.json"],
        stdin=wire([{"missing": 1}]),
    )
    assert code == EXIT_ERROR and "right table" in err
    code, _, err = cli("join", ["--on", "id", "-"], stdin=wire(left))
    assert code == EXIT_ERROR and "cannot come from stdin" in err
    code, _, err = cli(
        "join", ["--on", "id", f"{workdir}/missing.json"], stdin=wire(left)
    )
    assert code == EXIT_ERROR and "join:" in err


def test_select_empty_fields(cli) -> None:
    for fields in ("", ",", " , "):
        code, _, err = cli("select", [fields], stdin=wire(ROWS))
        assert code == EXIT_ERROR
        assert "no fields given" in err


def test_join_empty_on_and_empty_table_schema(cli, table, workdir) -> None:
    with open(f"{workdir}/right.json", "w", encoding="utf-8") as handle:
        json.dump([{"id": 1}], handle)
    left = [{"id": 1}]

    code, _, err = cli("join", ["--on", ",", f"{workdir}/right.json"], stdin=wire(left))
    assert code == EXIT_ERROR and "--on needs a field name" in err

    code, out, err = cli(
        "join",
        ["--schema", "--on", "id", f"{workdir}/right.json"],
        stdin=wire([]),
    )
    assert code == EXIT_SUCCESS and err == ""
    assert out.startswith("#table\n")
    assert table(out) == []

    with open(f"{workdir}/empty.json", "w", encoding="utf-8") as handle:
        json.dump([], handle)
    code, out, err = cli(
        "join",
        ["--schema", "--on", "id", f"{workdir}/empty.json"],
        stdin=wire(left),
    )
    assert code == EXIT_SUCCESS and err == ""
    assert out.startswith("#table\n")
    assert table(out) == []


def test_sort_numeric_nonstandard_values(cli, table) -> None:
    rows = [
        {"v": None},
        {"v": True},
        {"v": ""},
        {"v": "bad"},
        {"v": {"k": 1}},
        {"v": "2"},
        {"v": 1},
        {"v": 3},
    ]
    code, out, _ = cli("sort", ["v", "--numeric"], stdin=wire(rows))
    assert code == EXIT_SUCCESS
    assert [row["v"] for row in table(out)] == [
        1,
        "2",
        3,
        None,
        True,
        "",
        "bad",
        {"k": 1},
    ]


def test_sort_non_numeric_mixed_types(cli, table) -> None:
    rows = [
        {"v": None},
        {"v": True},
        {"v": False},
        {"v": {"a": 1}},
        {"v": [1]},
        {"v": "b"},
        {"v": "a"},
        {"v": 10},
        {"v": 2},
    ]
    code, out, _ = cli("sort", ["v"], stdin=wire(rows))
    assert code == EXIT_SUCCESS
    assert [row["v"] for row in table(out)] == [
        2,
        10,
        "a",
        "b",
        [1],
        {"a": 1},
        False,
        True,
        None,
    ]
