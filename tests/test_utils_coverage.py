"""Focused coverage tests for remaining branches in massuni.utils."""

from __future__ import annotations

import io
import subprocess
import sys

import pytest

from massuni import utils


class Widget:
    """A non-JSON type used to exercise type-name fallbacks."""

    pass


def test_as_rows_accepts_single_record_dict() -> None:
    record = {"name": "solo", "value": 1}
    assert utils.as_rows(record) == [record]


def test_load_data_file_reads_stdin_for_dash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("#scalar\n42\n"))
    assert utils.load_data_file("-") == 42


def test_load_data_file_reraises_when_csv_parser_explodes(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    path = tmp_path / "plain.txt"
    path.write_text("not json at all", encoding="utf-8")

    def explode(text: str) -> list[dict[str, str]]:
        raise RuntimeError("csv parser exploded")

    monkeypatch.setattr(utils, "parse_csv_text", explode)
    with pytest.raises(utils.DataError, match="not typed data"):
        utils.load_data_file(str(path))


def test_load_data_file_reraises_when_csv_has_only_header(tmp_path) -> None:
    path = tmp_path / "header_only.csv"
    path.write_text("a,b\n", encoding="utf-8")
    with pytest.raises(utils.DataError, match="not typed data"):
        utils.load_data_file(str(path))


def test_unwrap_text_returns_original_on_invalid_typed_data() -> None:
    for text in ("#table\nnot-json", "#scalar\nnot-json"):
        assert utils.unwrap_text(text) == text


def test_human_bytes_largest_units_and_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert utils.human_bytes(1024**7) == "1024.0E"

    # The final return is a defensive fallback after the largest unit. Exercise
    # it in-memory by removing "E" from the loop's unit tuple for this call.
    code = utils.human_bytes.__code__
    consts = list(code.co_consts)
    index = next(
        i
        for i, value in enumerate(consts)
        if isinstance(value, tuple) and "K" in value and "E" in value
    )
    consts[index] = tuple(unit for unit in consts[index] if unit != "E")
    monkeypatch.setattr(
        utils.human_bytes, "__code__", code.replace(co_consts=tuple(consts))
    )
    assert utils.human_bytes(1024**6) == "1024.0E"


def test_value_type_and_freeze_value_fallbacks() -> None:
    widget = Widget()
    assert utils._value_type(widget) == "Widget"
    assert utils.freeze_value(widget) == ("Widget", widget)


def broken_pipe_main() -> int:
    raise BrokenPipeError("pipe closed")


def interrupted_main() -> int:
    raise KeyboardInterrupt


def test_run_tool_broken_pipe_replaces_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentinel = io.StringIO()
    monkeypatch.setattr(utils, "open", lambda *args, **kwargs: sentinel, raising=False)
    original_stdout = sys.stdout
    try:
        with pytest.raises(SystemExit) as info:
            utils.run_tool(broken_pipe_main)
        assert info.value.code == utils.EXIT_SUCCESS
        assert sys.stdout is sentinel
    finally:
        sys.stdout = original_stdout


def test_run_tool_broken_pipe_survives_devnull_open_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_open(*args, **kwargs):
        raise OSError("devnull unavailable")

    monkeypatch.setattr(utils, "open", failing_open, raising=False)
    original_stdout = sys.stdout
    try:
        with pytest.raises(SystemExit) as info:
            utils.run_tool(broken_pipe_main)
        assert info.value.code == utils.EXIT_SUCCESS
        assert sys.stdout is original_stdout
    finally:
        sys.stdout = original_stdout


def test_run_tool_keyboard_interrupt_exits_130() -> None:
    with pytest.raises(SystemExit) as info:
        utils.run_tool(interrupted_main)
    assert info.value.code == utils.EXIT_INTERRUPTED


def test_tokenize_rejects_bad_string_literal() -> None:
    with pytest.raises(utils.ExpressionError, match="bad string literal"):
        utils.tokenize("'\\x'")


def test_expression_unexpected_token() -> None:
    with pytest.raises(utils.ExpressionError, match="unexpected token"):
        utils.eval_expr(")")


def test_expression_string_number_comparisons() -> None:
    assert utils.eval_expr('"10" < 20') is True
    assert utils.eval_expr('"2.5" < 3') is True
    assert utils.eval_expr('"abc" < 5') is False


def test_expression_comparison_type_error_and_unknown_operator() -> None:
    assert utils.eval_expr('"abc" < true') is False
    parser = utils._ExprParser([], None, False)
    assert parser.compare("not-an-operator", 1, 2) is False


def test_expression_unary_plus_parses_float_string() -> None:
    assert utils.eval_expr("+'1.5'") == 1.5


def test_expression_arithmetic_overflow_and_invalid_operands() -> None:
    with pytest.raises(utils.ExpressionError, match="numeric overflow"):
        utils.eval_expr("1e308 ** 2")

    parser = utils._ExprParser([], None, False)
    with pytest.raises(utils.ExpressionError, match="invalid operands"):
        parser.arith("+", 1, 2, lambda a, b: a + "oops")
    with pytest.raises(utils.ExpressionError, match="invalid operands"):
        parser.arith("+", 1, 2, lambda a, b: int("oops"))


def test_run_command_success(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(argv, 0, stdout="ok\n", stderr="")

    monkeypatch.setattr(utils.subprocess, "run", fake_run)
    result = utils.run_command(("echo", "hi"))
    assert result.returncode == 0
    assert result.stdout == "ok\n"
    assert captured["argv"] == ["echo", "hi"]
    assert captured["kwargs"] == {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "check": False,
    }


def test_run_command_missing_executable(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing_run(*args, **kwargs):
        raise FileNotFoundError(2, "No such file or directory")

    monkeypatch.setattr(utils.subprocess, "run", missing_run)
    with pytest.raises(utils.ToolError, match="required command not found: ghost-tool"):
        utils.run_command(["ghost-tool", "--help"])


def test_process_rows_skips_non_numeric_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run(argv):
        return subprocess.CompletedProcess(
            list(argv),
            0,
            stdout=(
                "not-a-pid line user 1 2 command\n42 1 alice 0.5 1.5 python app.py\n"
            ),
            stderr="",
        )

    monkeypatch.setattr(utils, "run_command", fake_run)
    assert utils.process_rows() == [
        {
            "pid": 42,
            "ppid": 1,
            "user": "alice",
            "cpu": 0.5,
            "mem": 1.5,
            "command": "python app.py",
        }
    ]


def test_numeric_values_parses_float_strings() -> None:
    rows = [{"v": "1.5"}, {"v": "1e2"}, {"v": "3"}, {"v": ""}, {"v": None}]
    assert utils.numeric_values(rows, "v") == [1.5, 100.0, 3]
