"""Fandango-based fuzz tests for massuni commands."""

from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from fandango import Fandango

from massuni.utils import EXIT_FAILURE, EXIT_SUCCESS

INT_SPEC = """
<start> ::= <digit> | <digit><digit> | "-" <digit> | "-" <digit><digit>
where -20 <= int(<start>) <= 20
"""

SMALL_INT_SPEC = """
<start> ::= <digit> | "-" <digit>
where -3 <= int(<start>) <= 3
"""

WORD_SPEC = "<start> ::= <ascii_lowercase_letter>{1,5}\n"

FIELD_SPEC = '<start> ::= "a" | "b" | "c"\n'

HEAD_SPEC = '<start> ::= "0" | "1" | "2" | "3"\n'

CALC_SPEC = """
<start> ::= <number> <op> <number>
<number> ::= <digit>{1,2}
<op> ::= "+" | "-" | "*"
"""

EXPR_SPEC = """
<start> ::= <number> " " <op> " " <number>
<number> ::= <digit>{1,2}
<op> ::= "==" | "!=" | "<" | ">" | "<=" | ">="
"""

SEQ_SPEC = """
<start> ::= <first> " " <step> " " <last>
<first> ::= <int>
<step> ::= <int>
<last> ::= <int>
<int> ::= <digit> | "-" <digit>
where int(<step>) != 0
"""

FILTER_SPEC = """
<start> ::= "a " <op> " " <number>
<op> ::= "==" | "!=" | "<" | ">" | "<=" | ">="
<number> ::= <digit> | <digit><digit>
"""

MAP_SPEC = '<start> ::= "x = a * " <digit> " + " <digit>\n'

REPLACE_SPEC = """
<start> ::= <word> ":" <word>
<word> ::= <ascii_lowercase_letter>{1,4}
"""


@lru_cache(maxsize=None)
def fuzz_strings(spec: str, count: int = 4, seed: int = 1) -> tuple[str, ...]:
    fan = Fandango(spec, use_cache=False, logging_level=logging.CRITICAL)
    trees = fan.fuzz(desired_solutions=count, max_generations=200, random_seed=seed)
    return tuple(str(tree) for tree in trees)


def wire(rows: list[dict[str, Any]]) -> str:
    return "#table\n" + json.dumps(rows) + "\n"


def compare(op: str, left: int, right: int) -> bool:
    return {
        "==": left == right,
        "!=": left != right,
        "<": left < right,
        ">": left > right,
        "<=": left <= right,
        ">=": left >= right,
    }[op]


def test_fuzz_calc_expressions(cli, scalar) -> None:
    for expression in fuzz_strings(CALC_SPEC, 5):
        match = re.fullmatch(r"(\d+)([+\-*])(\d+)", expression)
        assert match is not None, expression
        left, op, right = int(match[1]), match[2], int(match[3])
        expected = {"+": left + right, "-": left - right, "*": left * right}[op]
        code, out, err = cli("calc", [expression])
        assert code == EXIT_SUCCESS and err == ""
        assert scalar(out) == expected


def test_fuzz_expr_comparisons(cli, scalar) -> None:
    for expression in fuzz_strings(EXPR_SPEC, 5):
        match = re.fullmatch(r"(\d+) (==|!=|<=|>=|<|>) (\d+)", expression)
        assert match is not None, expression
        left, op, right = int(match[1]), match[2], int(match[3])
        code, out, err = cli("expr", [expression])
        assert code == EXIT_SUCCESS and err == ""
        assert scalar(out) is compare(op, left, right)


def test_fuzz_seq_ranges(cli, table) -> None:
    for text in fuzz_strings(SEQ_SPEC, 5):
        first, step, last = (int(part) for part in text.split())
        in_range = (step > 0 and first <= last) or (step < 0 and first >= last)
        stop = last + 1 if step > 0 else last - 1
        expected = list(range(first, stop, step)) if in_range else []
        code, out, err = cli("seq", text.split())
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == [{"value": value} for value in expected]


def test_fuzz_test_string_conditions(cli) -> None:
    for word in fuzz_strings(WORD_SPEC, 5):
        assert cli("test", [word, "=", word])[0] == EXIT_SUCCESS
        assert cli("test", ["-n", word])[0] == EXIT_SUCCESS
        assert cli("test", [word, "=", word + "x"])[0] == EXIT_FAILURE


def test_fuzz_select_columns(cli, table) -> None:
    fields = list(dict.fromkeys(fuzz_strings(FIELD_SPEC, 3)))
    values = [int(value) for value in fuzz_strings(INT_SPEC, 6)]
    assert len(values) == 6
    rows = [
        {"a": values[0], "b": values[1], "c": values[2]},
        {"a": values[3], "b": values[4], "c": values[5]},
    ]
    expected = [{field: row[field] for field in fields} for row in rows]
    code, out, err = cli("select", fields, stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    result = table(out)
    assert result == expected
    assert list(result[0]) == fields


def test_fuzz_filter_predicates(cli, table) -> None:
    values = [int(value) for value in fuzz_strings(INT_SPEC, 5)]
    rows = [{"a": value} for value in values]
    for predicate in fuzz_strings(FILTER_SPEC, 5):
        match = re.fullmatch(r"a (==|!=|<=|>=|<|>) (\d+)", predicate)
        assert match is not None, predicate
        op, threshold = match[1], int(match[2])
        expected = [row for row in rows if compare(op, row["a"], threshold)]
        code, out, err = cli("filter", [predicate], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected


def test_fuzz_sort_order(cli, table) -> None:
    values = [int(value) for value in fuzz_strings(INT_SPEC, 8)]
    rows = [{"a": values[index], "b": values[index + 4]} for index in range(4)]
    for field in ("a", "b"):
        expected = sorted(rows, key=lambda row: row[field])
        code, out, err = cli("sort", [field, "--numeric"], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected
        expected_reverse = sorted(rows, key=lambda row: row[field], reverse=True)
        code, out, _ = cli("sort", [field, "--numeric", "--reverse"], stdin=wire(rows))
        assert code == EXIT_SUCCESS and table(out) == expected_reverse


def test_fuzz_unique_rows(cli, table) -> None:
    values = [int(value) for value in fuzz_strings(SMALL_INT_SPEC, 5)]
    rows = [{"a": value} for value in values]
    expected = []
    seen: set[int] = set()
    for row in rows:
        if row["a"] not in seen:
            seen.add(row["a"])
            expected.append(row)
    code, out, err = cli("unique", ["a"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected


def test_fuzz_group_rows(cli, table) -> None:
    values = [int(value) for value in fuzz_strings(SMALL_INT_SPEC, 5)]
    rows = [{"a": value, "i": index} for index, value in enumerate(values)]
    code, out, err = cli("group", ["a"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    expected: list[dict[str, Any]] = []
    by_value: dict[int, dict[str, Any]] = {}
    for row in rows:
        if row["a"] not in by_value:
            group = {"a": row["a"], "count": 0, "rows": []}
            by_value[row["a"]] = group
            expected.append(group)
        by_value[row["a"]]["count"] += 1
        by_value[row["a"]]["rows"].append(row)
    assert table(out) == expected


def test_fuzz_count_values(cli, table, scalar) -> None:
    values = [int(value) for value in fuzz_strings(SMALL_INT_SPEC, 5)]
    rows = [{"a": value} for value in values]
    code, out, err = cli("count", stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == len(rows)
    code, out, err = cli("count", ["a"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    expected: dict[int, int] = {}
    for value in values:
        expected[value] = expected.get(value, 0) + 1
    counts = table(out)
    assert {row["value"]: row["count"] for row in counts} == expected
    assert sum(row["count"] for row in counts) == len(rows)


def test_fuzz_head_rows(cli, table) -> None:
    rows = [{"a": index} for index in range(5)]
    for text in fuzz_strings(HEAD_SPEC, 4):
        count = int(text)
        code, out, err = cli("head", [text], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == rows[:count]


def test_fuzz_tail_rows(cli, table) -> None:
    rows = [{"a": index} for index in range(5)]
    for text in fuzz_strings(HEAD_SPEC, 4):
        count = int(text)
        expected = rows[-count:] if count else []
        code, out, err = cli("tail", [text], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected


def test_fuzz_map_expressions(cli, table) -> None:
    rows = [{"a": value} for value in (-2, 0, 3)]
    for expression in fuzz_strings(MAP_SPEC, 4):
        match = re.fullmatch(r"x = a \* (\d) \+ (\d)", expression)
        assert match is not None, expression
        multiplier, offset = int(match[1]), int(match[2])
        code, out, err = cli("map", [expression], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        expected = [
            {"a": row["a"], "x": row["a"] * multiplier + offset} for row in rows
        ]
        assert table(out) == expected


def test_fuzz_replace_literals(cli, table) -> None:
    texts = fuzz_strings(WORD_SPEC, 3)
    for pair in fuzz_strings(REPLACE_SPEC, 4):
        pattern, replacement = pair.split(":", 1)
        rows = [{"a": text} for text in (*texts, pattern)]
        expected = [{"a": row["a"].replace(pattern, replacement)} for row in rows]
        code, out, err = cli("replace", [pattern, replacement], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected


def test_fuzz_flatten_lists(cli, table) -> None:
    values = [int(value) for value in fuzz_strings(INT_SPEC, 6)]
    rows = [
        {"name": "first", "tags": values[:3]},
        {"name": "second", "tags": values[3:]},
    ]
    expected = [
        {"name": row["name"], "tags": tag} for row in rows for tag in row["tags"]
    ]
    code, out, err = cli("flatten", ["tags"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected


def test_fuzz_join_tables(cli, table, tmp_path: Path) -> None:
    keys = [int(value) for value in fuzz_strings(SMALL_INT_SPEC, 3)]
    names = fuzz_strings(WORD_SPEC, 2)
    scores = [int(value) for value in fuzz_strings(INT_SPEC, 2)]
    left = [
        {"id": keys[0], "name": names[0]},
        {"id": keys[1], "name": names[1]},
    ]
    right = [
        {"id": keys[2], "score": scores[0]},
        {"id": keys[0], "score": scores[1]},
    ]
    right_path = tmp_path / "right.json"
    right_path.write_text(json.dumps(right), encoding="utf-8")
    expected = []
    for left_row in left:
        for right_row in right:
            if left_row["id"] == right_row["id"]:
                merged = dict(left_row)
                merged["score"] = right_row["score"]
                expected.append(merged)
    code, out, err = cli("join", [str(right_path), "--on", "id"], stdin=wire(left))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected


def test_fuzz_from_json(cli, table) -> None:
    values = [int(value) for value in fuzz_strings(INT_SPEC, 4)]
    words = fuzz_strings(WORD_SPEC, 4)
    rows = [{"a": value, "b": word} for value, word in zip(values, words)]
    code, out, err = cli("from-json", stdin=json.dumps(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows


def test_fuzz_from_csv(cli, table) -> None:
    words = fuzz_strings(WORD_SPEC, 8)
    rows = [
        {"a": words[0], "b": words[1]},
        {"a": words[2], "b": words[3]},
        {"a": words[4], "b": words[5]},
        {"a": words[6], "b": words[7]},
    ]
    text = "a,b\n" + "\n".join(f"{row['a']},{row['b']}" for row in rows) + "\n"
    code, out, err = cli("from-csv", stdin=text)
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows


def test_fuzz_read_lines(cli, table, tmp_path: Path) -> None:
    lines = fuzz_strings(WORD_SPEC, 5)
    path = tmp_path / "lines.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    expected = [
        {"line": number, "text": text} for number, text in enumerate(lines, start=1)
    ]
    code, out, err = cli("read", [str(path)])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected
    code, out, err = cli("read", ["--reverse", str(path)])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == list(reversed(expected))


def test_fuzz_search_literal(cli, table, tmp_path: Path) -> None:
    words = fuzz_strings(WORD_SPEC, 3)
    pattern, other = words[0], words[1]
    lines = [pattern, other, pattern + other]
    path = tmp_path / "search.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    expected = []
    for number, line in enumerate(lines, start=1):
        column = line.find(pattern)
        if column != -1:
            expected.append(
                {
                    "file": str(path),
                    "line": number,
                    "column": column + 1,
                    "text": line,
                }
            )
    code, out, err = cli("search", ["--literal", pattern, str(path)])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected
