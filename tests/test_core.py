"""Tests for shared utilities, serializers, and format dispatchers."""

from __future__ import annotations

import json

import pytest

from massuni import utils
from massuni.utils import EXIT_ERROR, EXIT_SUCCESS


def test_wire_protocol_roundtrip() -> None:
    rows = [{"name": "a", "size": 1}, {"name": "b", "size": 2}]
    encoded = utils.encode_data(rows)
    assert encoded.startswith("#table\n")
    assert utils.parse_data(encoded) == rows
    assert utils.kind_of(rows) == "table"
    assert utils.kind_of("text") == "scalar"
    assert utils.parse_data('#scalar\n"hello"\n') == "hello"
    assert utils.parse_data("") == []
    assert utils.parse_data('[{"x": 1}]') == [{"x": 1}]


def test_wire_protocol_errors() -> None:
    with pytest.raises(utils.DataError):
        utils.parse_data("#table\nnot-json")
    with pytest.raises(utils.DataError):
        utils.parse_data('#table\n{"not": "a list"}')
    with pytest.raises(utils.DataError):
        utils.parse_data("plain text")
    with pytest.raises(utils.DataError):
        utils.as_rows("scalar")


def test_rendering_and_formatting_helpers() -> None:
    rows = [{"name": "a", "size": 2048, "ok": True, "extra": None}]
    rendered = utils.render_table(rows, human=True)
    assert "name" in rendered
    assert "2.0K" in rendered
    assert "true" in rendered
    assert utils.render_table([]) == "(no rows)"
    assert utils.render_table([{}]) == "(empty rows)"
    assert utils.render_scalar("hello") == "hello"
    assert utils.render_scalar(None) == ""
    assert utils.render_scalar(3) == "3"
    assert utils.render_scalar(True) == "true"
    assert utils.render_scalar([1, 2]) == "[\n  1,\n  2\n]"
    assert utils.human_bytes(-2048) == "-2.0K"
    assert utils.human_bytes(512) == "512B"
    assert utils.format_value([1, 2]) == "[1,2]"
    assert utils.format_value(None) == ""
    assert utils.format_value(False) == "false"
    assert utils.iso_time(0) == "1970-01-01T00:00:00+00:00"


def test_text_and_csv_helpers() -> None:
    assert utils.parse_csv_text("") == []
    rows = utils.parse_csv_text("a,b\n1,2\n3,\n")
    assert rows == [{"a": "1", "b": "2"}, {"a": "3", "b": ""}]
    assert utils.to_csv_text([]) == ""
    assert utils.to_csv_text({"a": 1, "b": None}).splitlines()[1] == "1,"
    assert utils.to_csv_text("solo") == "solo\n"
    assert utils.to_plain_text("#not-typed") == "#not-typed\n"
    with pytest.raises(utils.DataError):
        utils.to_plain_text([{"a": 1, "b": 2}])
    with pytest.raises(utils.DataError):
        utils.to_plain_text([{"a": 1}], field="missing")
    assert utils.to_plain_text([], field=None) == ""
    assert utils.unwrap_text("plain") == "plain"
    assert utils.unwrap_text('#scalar\n"hello"\n') == "hello"
    assert utils.unwrap_text('#table\n[{"line":1,"text":"a"}]\n') == "a"
    assert utils.unwrap_text("#table\n[1,2]\n").startswith("#table")


def test_value_helpers() -> None:
    assert utils.split_names(["a,b", "c"]) == ["a", "b", "c"]
    assert utils.freeze_value({"b": 1, "a": [True, None]}) == (
        "dict",
        (("a", ("list", (("bool", True), ("null", None)))), ("b", ("number", 1))),
    )
    assert utils.freeze_value("ABC", ignore_case=True) == ("str", "abc")
    assert utils.freeze_value(1.5) == ("number", 1.5)
    rows = [{"n": "2"}, {"n": 3}, {"n": ""}, {"n": None}]
    assert utils.numeric_values(rows, "n") == [2, 3]
    with pytest.raises(utils.DataError):
        utils.numeric_values([{"n": "x"}], "n")
    with pytest.raises(utils.DataError):
        utils.numeric_values([{"n": True}], "n")
    with pytest.raises(utils.DataError):
        utils.numeric_values([{"n": [1]}], "n")
    with pytest.raises(utils.DataError):
        utils.numeric_values(rows, "missing")


def test_safe_extract_path_rejects_traversal() -> None:
    assert utils.safe_extract_path("/tmp/out", "a.txt").endswith("/out/a.txt")
    with pytest.raises(utils.ToolError):
        utils.safe_extract_path("/tmp/out", "../escape.txt")


def test_expression_language() -> None:
    record = {"score": 120, "name": "Alice", "nested": {"x": 2}, "text": "10"}
    assert utils.eval_expr("score > 100 and name == 'alice'", record, ignore_case=True)
    assert utils.eval_expr("score + 5 * 2 == 130", record)
    assert utils.eval_expr("nested.x * 3", record) == 6
    assert utils.eval_expr("text + 5", record) == 15
    assert utils.eval_expr("not (score < 50) and true", record)
    assert utils.eval_expr("missing == null", record)
    assert utils.eval_expr("'a' + 'b' == 'ab'")
    assert utils.eval_expr("2 ** 3 // 2 % 3") == 1
    assert utils.eval_expr("7 / 2") == 3.5
    assert utils.eval_expr("5 // 2") == 2
    assert utils.eval_expr("5 % 2") == 1
    assert utils.eval_expr("-3 + +2") == -1
    assert utils.eval_expr("name < 'Bob'", record) is True
    assert utils.eval_expr("missing < 1", record) is False
    assert utils.eval_expr("score < 'x'", record) is False
    assert utils.eval_expr("name == 1", record) is False
    assert utils.eval_expr("false || true") is True
    assert utils.eval_expr("!false") is True
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("   ")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("1 +")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("(1 + 2")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("@")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("'unterminated")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("unknown + 1")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("not_a_number + 1", {"not_a_number": "abc"})
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("1 / 0")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("(-1) ** 0.5")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("1 2")
    with pytest.raises(utils.ExpressionError):
        utils.eval_expr("true + 1")


def test_to_table_renders_table_and_scalar(cli) -> None:
    code, out, err = cli("to-table", stdin='#table\n[{"a":1,"b":"x"}]\n')
    assert code == EXIT_SUCCESS and err == ""
    assert "a" in out and "b" in out and "x" in out
    code, out, _ = cli("to-table", stdin="#scalar\n42\n")
    assert code == EXIT_SUCCESS and out.strip() == "42"
    code, out, _ = cli("to-table", ["--human"], stdin='#table\n[{"size":2048}]\n')
    assert "2.0K" in out
    code, out, _ = cli("to-table", ["--quiet"], stdin='#table\n[{"a":1}]\n')
    assert code == EXIT_SUCCESS and out == ""
    code, _, err = cli("to-table", stdin="not data")
    assert code == EXIT_ERROR and "to-table:" in err


def test_to_json_and_to_csv(cli) -> None:
    code, out, err = cli("to-json", stdin='#table\n[{"a":1}]\n')
    assert code == EXIT_SUCCESS and err == ""
    assert json.loads(out) == [{"a": 1}]
    code, out, _ = cli("to-csv", stdin='#table\n[{"a":1,"b":"x"}]\n')
    assert code == EXIT_SUCCESS and out.splitlines() == ["a,b", "1,x"]
    code, out, _ = cli("to-csv", stdin='#scalar\n"hi"\n')
    assert code == EXIT_SUCCESS and out == "hi\n"
    code, _, err = cli("to-json", stdin="#table\nbad")
    assert code == EXIT_ERROR and "invalid data" in err


def test_to_plain(cli) -> None:
    code, out, _ = cli("to-plain", stdin='#table\n[{"name":"a"},{"name":"b"}]\n')
    assert code == EXIT_SUCCESS and out == "a\nb\n"
    code, out, _ = cli("to-plain", ["--field", "b"], stdin='#table\n[{"a":1,"b":2}]\n')
    assert code == EXIT_SUCCESS and out == "2\n"
    code, out, _ = cli("to-plain", stdin='#scalar\n"hello"\n')
    assert code == EXIT_SUCCESS and out == "hello\n"
    code, _, err = cli("to-plain", stdin='#table\n[{"a":1,"b":2}]\n')
    assert code == EXIT_ERROR and "needs --field" in err
    code, _, err = cli("to-plain", ["--field", "nope"], stdin='#table\n[{"a":1}]\n')
    assert code == EXIT_ERROR and "no such field" in err


def test_from_json(cli, table, scalar, data_dir) -> None:
    code, out, _ = cli("from-json", stdin='[{"a": 1}]')
    assert code == EXIT_SUCCESS and table(out) == [{"a": 1}]
    code, out, _ = cli("from-json", stdin='{"a": 1}')
    assert code == EXIT_SUCCESS and scalar(out) == {"a": 1}
    code, out, _ = cli("from-json", [f"{data_dir}/data.json"])
    assert code == EXIT_SUCCESS and scalar(out)["total"] == 2
    code, out, _ = cli("from-json", stdin='#scalar\n"[1, 2]"\n')
    assert code == EXIT_SUCCESS and scalar(out) == [1, 2]
    code, out, _ = cli(
        "from-json", stdin='#table\n[{"line":1,"text":"[1,"},{"line":2,"text":"2]"}]\n'
    )
    assert code == EXIT_SUCCESS and scalar(out) == [1, 2]
    code, _, err = cli("from-json", stdin="not json")
    assert code == EXIT_ERROR and "invalid JSON" in err
    code, _, err = cli("from-json", ["/data/missing.json"])
    assert code == EXIT_ERROR and "from-json:" in err


def test_from_csv(cli, table, data_dir) -> None:
    code, out, _ = cli("from-csv", stdin="a,b\n1,2\n")
    assert code == EXIT_SUCCESS and table(out) == [{"a": "1", "b": "2"}]
    code, out, _ = cli("from-csv", [f"{data_dir}/table.csv"])
    assert code == EXIT_SUCCESS and table(out)[0]["name"] == "a"
    code, out, _ = cli("from-csv", stdin='#scalar\n"x,y\\n1,2\\n"\n')
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli("from-csv", stdin="")
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("from-csv", [f"{data_dir}/missing.csv"])
    assert code == EXIT_ERROR and "from-csv:" in err


def test_to_dispatcher(cli, table) -> None:
    code, out, _ = cli("to", ["json"], stdin='#scalar\n"hi"\n')
    assert code == EXIT_SUCCESS and '"hi"' in out
    code, out, _ = cli("to", ["table"], stdin='#table\n[{"a":1}]\n')
    assert code == EXIT_SUCCESS and "a" in out and "1" in out
    code, out, _ = cli("to", ["csv"], stdin='#table\n[{"a":1,"b":"x"}]\n')
    assert code == EXIT_SUCCESS and out.splitlines() == ["a,b", "1,x"]
    code, out, _ = cli("to", ["plain"], stdin='#table\n[{"name":"a"},{"name":"b"}]\n')
    assert code == EXIT_SUCCESS and out == "a\nb\n"
    code, out, _ = cli("to", ["--help"])
    assert code == EXIT_SUCCESS and "dispatch" in out
    code, out, _ = cli("to", ["-h"])
    assert code == EXIT_SUCCESS and "dispatch" in out
    code, out, _ = cli("to", ["--version"])
    assert code == EXIT_SUCCESS and "to " in out
    code, out, _ = cli("to")
    assert code == EXIT_SUCCESS and "dispatch" in out
    code, _, err = cli("to", ["bogus"], stdin="#table\n[]\n")
    assert code == EXIT_ERROR and "unknown format" in err


def test_from_dispatcher(cli, table) -> None:
    code, out, _ = cli("from", ["json"], stdin='[{"a": 1}]')
    assert code == EXIT_SUCCESS and table(out) == [{"a": 1}]
    code, out, _ = cli("from", ["csv"], stdin="a,b\n1,2\n")
    assert code == EXIT_SUCCESS and table(out) == [{"a": "1", "b": "2"}]
    code, out, _ = cli("from", ["--help"])
    assert code == EXIT_SUCCESS and "dispatch" in out
    code, out, _ = cli("from", ["-h"])
    assert code == EXIT_SUCCESS and "dispatch" in out
    code, out, _ = cli("from", ["--version"])
    assert code == EXIT_SUCCESS and "from " in out
    code, out, _ = cli("from")
    assert code == EXIT_SUCCESS and "dispatch" in out
    code, _, err = cli("from", ["bogus"], stdin="x")
    assert code == EXIT_ERROR and "unknown format" in err
