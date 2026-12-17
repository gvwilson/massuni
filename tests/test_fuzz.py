"""Fandango-based fuzz tests for massuni commands."""

from __future__ import annotations

import csv
import io
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from fandango import Fandango

from massuni.utils import EXIT_ERROR, EXIT_FAILURE, EXIT_SUCCESS

SEEDS = (1, 2, 3)

INT_SPEC = """
<start> ::= <integer>
<integer> ::= <digit>{1,3} | "-" <digit>{1,3}
where -150 <= int(<start>) <= 150
"""

SMALL_INT_SPEC = """
<start> ::= <digit> | "-" <digit>
where -4 <= int(<start>) <= 4
"""

WORD_SPEC = "<start> ::= <ascii_lowercase_letter>{1,7}\n"

TOKEN_SPEC = "<start> ::= <ascii_letter>{1,7}\n"

FIELD_SPEC = '<start> ::= "a" | "b" | "c" | "d" | "e"\n'

COUNT_SPEC = '<start> ::= "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8"\n'

CALC_SPEC = """
<start> ::= <left> <op> <right>
<left> ::= <number>
<right> ::= <number>
<number> ::= <digit>{1,3}
<op> ::= "+" | "-" | "*" | "//" | "%"
where int(<right>) != 0
"""

EXPR_SPEC = """
<start> ::= <comparison> <logic> <comparison>
<comparison> ::= <number> " " <op> " " <number>
<logic> ::= " and " | " or "
<number> ::= <digit>{1,3}
<op> ::= "==" | "!=" | "<" | ">" | "<=" | ">="
"""

SEQ_SPEC = """
<start> ::= <first> " " <step> " " <last>
<first> ::= <int>
<step> ::= <int>
<last> ::= <int>
<int> ::= <number> | "-" <number>
<number> ::= <digit>{1,3}
where int(<step>) != 0 and -20 <= int(<first>) <= 20 and -20 <= int(<step>) <= 20 and -20 <= int(<last>) <= 20
"""

FILTER_SPEC = """
<start> ::= <term> <join> <term>
<term> ::= <field> " " <op> " " <number>
<field> ::= "a" | "b"
<join> ::= " and " | " or "
<op> ::= "==" | "!=" | "<" | ">" | "<=" | ">="
<number> ::= <digit> | <digit><digit>
"""

MAP_SPEC = """
<start> ::= "x = a " <op> " " <digit> " + " <digit>
<op> ::= "+" | "-" | "*"
"""

MAP_BOOL_SPEC = """
<start> ::= "flag = a " <op> " " <digit>
<op> ::= "<" | ">" | "==" | "!="
"""

REPLACE_SPEC = """
<start> ::= <pattern> ":" <replacement>
<pattern> ::= <word> | <word> "+" | "(" <word> ")" | <letter> "." <letter>
<replacement> ::= <word>
<word> ::= <ascii_lowercase_letter>{1,4}
<letter> ::= <ascii_lowercase_letter>
"""

SEARCH_PATTERN_SPEC = """
<start> ::= <pattern>
<pattern> ::= <word> | <word> "+" | <letter> ".*" <letter> | "[" <letters> "]+"
<word> ::= <ascii_lowercase_letter>{1,4}
<letter> ::= <ascii_lowercase_letter>
<letters> ::= "a" | "b" | "c"
"""

BAD_JSON_SPEC = '<start> ::= "{" <ascii_lowercase_letter>{1,4}\n'


@lru_cache(maxsize=None)
def fuzz_strings(spec: str, count: int = 4, seed: int = 1) -> tuple[str, ...]:
    fan = Fandango(spec, use_cache=False, logging_level=logging.CRITICAL)
    trees = fan.fuzz(desired_solutions=count, max_generations=300, random_seed=seed)
    return tuple(str(tree) for tree in trees)


@lru_cache(maxsize=None)
def fuzz_pool(spec: str, count: int = 4) -> tuple[str, ...]:
    values: list[str] = []
    for seed in SEEDS:
        for value in fuzz_strings(spec, count, seed):
            if value not in values:
                values.append(value)
    assert values, spec
    return tuple(values)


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


def pick(values: list[Any], count: int) -> list[Any]:
    return [values[index % len(values)] for index in range(count)]


def test_fuzz_calc_expressions(cli, scalar) -> None:
    for expression in fuzz_pool(CALC_SPEC):
        match = re.fullmatch(r"(\d+)(//|[+\-*%])(\d+)", expression)
        assert match is not None, expression
        left, op, right = int(match[1]), match[2], int(match[3])
        expected = {
            "+": left + right,
            "-": left - right,
            "*": left * right,
            "//": left // right,
            "%": left % right,
        }[op]
        code, out, err = cli("calc", [expression])
        assert code == EXIT_SUCCESS and err == ""
        assert scalar(out) == expected
    code, out, err = cli("calc", ["(2 + 3) * 4"])
    assert code == EXIT_SUCCESS and err == "" and scalar(out) == 20
    code, _, err = cli("calc", ["1 / 0"])
    assert code == EXIT_ERROR and "division by zero" in err
    code, _, err = cli("calc", ["2 > 1"])
    assert code == EXIT_ERROR and "did not produce a number" in err


def test_fuzz_expr_comparisons(cli, scalar) -> None:
    pattern = re.compile(
        r"(\d+) (==|!=|<=|>=|<|>) (\d+) (and|or) (\d+) (==|!=|<=|>=|<|>) (\d+)"
    )
    for expression in fuzz_pool(EXPR_SPEC):
        match = pattern.fullmatch(expression)
        assert match is not None, expression
        left = compare(match[2], int(match[1]), int(match[3]))
        right = compare(match[6], int(match[5]), int(match[7]))
        expected = (left and right) if match[4] == "and" else (left or right)
        code, out, err = cli("expr", [expression])
        assert code == EXIT_SUCCESS and err == ""
        assert scalar(out) is expected
    code, out, _ = cli("expr", ["'a' == 'A'", "--ignore-case"])
    assert code == EXIT_SUCCESS and scalar(out) is True
    for bad in ("1 +", "unknown + 1", "1 2"):
        code, _, err = cli("expr", [bad])
        assert code == EXIT_ERROR and err != ""


def test_fuzz_seq_ranges(cli, table) -> None:
    for text in fuzz_pool(SEQ_SPEC):
        parts = text.split()
        assert len(parts) == 3, text
        first, step, last = (int(part) for part in parts)
        in_range = (step > 0 and first <= last) or (step < 0 and first >= last)
        stop = last + 1 if step > 0 else last - 1
        expected = list(range(first, stop, step)) if in_range else []
        code, out, err = cli("seq", parts)
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == [{"value": value} for value in expected]
        code, out, _ = cli("seq", [*parts, "--reverse"])
        assert code == EXIT_SUCCESS
        assert table(out) == [{"value": value} for value in reversed(expected)]
    for bad, message in (
        (["1", "0", "3"], "step must not be zero"),
        (["1", "2", "3", "4"], "one to three"),
        (["abc"], "not a number"),
    ):
        code, _, err = cli("seq", bad)
        assert code == EXIT_ERROR and message in err


def test_fuzz_test_string_conditions(cli) -> None:
    tokens = list(fuzz_pool(TOKEN_SPEC))
    for token in tokens:
        assert cli("test", [token, "=", token])[0] == EXIT_SUCCESS
        assert cli("test", [token, "!=", token])[0] == EXIT_FAILURE
        assert cli("test", ["-n", token])[0] == EXIT_SUCCESS
        assert cli("test", [token, "<", token])[0] == EXIT_FAILURE
    for left, right in zip(tokens, tokens[1:]):
        expected = left < right
        code = cli("test", [left, "<", right])[0]
        assert code == (EXIT_SUCCESS if expected else EXIT_FAILURE)
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    for left, right in zip(pick(values, 5), pick(values, 5)[1:]):
        for op, fn in (
            ("-eq", left == right),
            ("-ne", left != right),
            ("-lt", left < right),
            ("-le", left <= right),
            ("-gt", left > right),
            ("-ge", left >= right),
        ):
            code = cli("test", [str(left), op, str(right)])[0]
            assert code == (EXIT_SUCCESS if fn else EXIT_FAILURE)
    assert cli("test", ["-z", ""])[0] == EXIT_SUCCESS
    assert cli("test", ["-z", "x"])[0] == EXIT_FAILURE
    assert cli("test", ["(", "-n", "x", ")", "--and", "-z", ""])[0] == EXIT_SUCCESS
    code, _, err = cli("test", ["-f", "/no/such/path"])
    assert code == EXIT_FAILURE and err == ""
    code, _, err = cli("test", [])
    assert code == EXIT_ERROR and "missing test expression" in err


def test_fuzz_select_columns(cli, table) -> None:
    fields_pool = list(dict.fromkeys(fuzz_pool(FIELD_SPEC)))
    all_fields = ["a", "b", "c", "d", "e"]
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    rows = [
        {
            field: values[(row_index * len(all_fields) + col) % len(values)]
            for col, field in enumerate(all_fields)
        }
        for row_index in range(2)
    ]
    selections = [fields_pool, fields_pool[:2], fields_pool[-2:]]
    for fields in selections:
        variants = [[*fields], [",".join(fields)]]
        for args in variants:
            expected = [{field: row[field] for field in fields} for row in rows]
            code, out, err = cli("select", args, stdin=wire(rows))
            assert code == EXIT_SUCCESS and err == ""
            result = table(out)
            assert result == expected
            assert list(result[0]) == fields
    sparse = [{"a": 1}, {"b": 2}]
    code, out, err = cli("select", ["a", "b"], stdin=wire(sparse))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"a": 1, "b": None}, {"a": None, "b": 2}]
    code, out, _ = cli("select", ["a"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("select", ["missing"], stdin=wire(rows))
    assert code == EXIT_ERROR and "no such field" in err


def test_fuzz_filter_predicates(cli, table) -> None:
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    rows = [
        {"a": values[index % len(values)], "b": values[(index + 1) % len(values)]}
        for index in range(5)
    ]
    pattern = re.compile(
        r"([ab]) (==|!=|<=|>=|<|>) (\d+) (and|or) ([ab]) (==|!=|<=|>=|<|>) (\d+)"
    )
    for predicate in fuzz_pool(FILTER_SPEC):
        match = pattern.fullmatch(predicate)
        assert match is not None, predicate
        expected = []
        for row in rows:
            first = compare(match[2], row[match[1]], int(match[3]))
            second = compare(match[6], row[match[5]], int(match[7]))
            keep = (first and second) if match[4] == "and" else (first or second)
            if keep:
                expected.append(row)
        code, out, err = cli("filter", [predicate], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected
    code, out, _ = cli("filter", ["a > 1000"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == []
    code, out, _ = cli("filter", ["a > 0"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("filter", ["a >"], stdin=wire(rows))
    assert code == EXIT_ERROR and err != ""


def test_fuzz_sort_order(cli, table) -> None:
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    rows = [
        {"a": values[index % len(values)], "b": values[(index + 2) % len(values)]}
        for index in range(5)
    ]
    for fields in (["a"], ["b"], ["a", "b"]):
        for reverse in (False, True):
            args = [*fields, "--numeric"]
            if reverse:
                args.append("--reverse")
            expected = sorted(
                rows,
                key=lambda row: tuple(row[field] for field in fields),
                reverse=reverse,
            )
            code, out, err = cli("sort", args, stdin=wire(rows))
            assert code == EXIT_SUCCESS and err == ""
            result = table(out)
            assert result == expected
            assert len(result) == len(rows)
    ties = [
        {"a": 1, "b": 3},
        {"a": 1, "b": 1},
        {"a": 2, "b": 2},
        {"a": 1, "b": 2},
    ]
    code, out, err = cli("sort", ["a"], stdin=wire(ties))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == sorted(ties, key=lambda row: row["a"])
    names = list(fuzz_pool(TOKEN_SPEC))
    name_rows = [{"name": name} for name in names[:8]]
    expected = sorted(name_rows, key=lambda row: row["name"].casefold())
    code, out, err = cli("sort", ["name", "--ignore-case"], stdin=wire(name_rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected
    mixed = [{"v": "not-a-number"}, {"v": 2}, {"v": 1}, {"v": None}, {"v": True}]
    code, out, err = cli("sort", ["v", "--numeric"], stdin=wire(mixed))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"v": 1},
        {"v": 2},
        {"v": "not-a-number"},
        {"v": None},
        {"v": True},
    ]
    code, out, _ = cli("sort", ["a"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("sort", ["missing"], stdin=wire(rows))
    assert code == EXIT_ERROR and "no such field" in err


def test_fuzz_unique_rows(cli, table) -> None:
    values = [int(value) for value in fuzz_pool(SMALL_INT_SPEC)]
    rows = [{"a": values[index % len(values)], "b": index % 2} for index in range(6)]
    rows.append({"a": rows[0]["a"], "b": 0})
    code, out, err = cli("unique", stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    expected_rows = []
    for row in rows:
        if row not in expected_rows:
            expected_rows.append(row)
    assert table(out) == expected_rows
    code, out, err = cli("unique", ["a"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    expected_a = []
    seen = set()
    for row in rows:
        if row["a"] not in seen:
            seen.add(row["a"])
            expected_a.append(row)
    assert table(out) == expected_a
    tokens = list(fuzz_pool(TOKEN_SPEC))[:4]
    case_rows = [{"name": token} for token in tokens]
    case_rows += [{"name": token.swapcase()} for token in tokens]
    expected_case = []
    seen_case: set[str] = set()
    for row in case_rows:
        key = row["name"].casefold()
        if key not in seen_case:
            seen_case.add(key)
            expected_case.append(row)
    code, out, err = cli("unique", ["name", "--ignore-case"], stdin=wire(case_rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected_case
    code, out, _ = cli("unique", stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("unique", ["missing"], stdin=wire(rows))
    assert code == EXIT_ERROR and "no such field" in err


def test_fuzz_group_rows(cli, table) -> None:
    values = [int(value) for value in fuzz_pool(SMALL_INT_SPEC)]
    rows = [{"a": values[index % len(values)], "i": index} for index in range(6)]
    rows.append({"a": rows[0]["a"], "i": len(rows)})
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
    result = table(out)
    assert result == expected
    assert sum(group["count"] for group in result) == len(rows)
    assert all(group["rows"] for group in result)
    code, out, _ = cli("group", ["--reverse", "a"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == list(reversed(expected))
    tokens = list(fuzz_pool(TOKEN_SPEC))[:4]
    token_rows = [{"name": token} for token in tokens]
    token_rows += [{"name": token.swapcase(), "extra": token} for token in tokens]
    code, out, err = cli("group", ["name", "--ignore-case"], stdin=wire(token_rows))
    assert code == EXIT_SUCCESS and err == ""
    groups = table(out)
    assert sum(group["count"] for group in groups) == len(token_rows)
    assert {str(group["name"]).casefold() for group in groups} == {
        token.casefold() for token in tokens
    }
    code, out, _ = cli("group", ["a"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("group", ["missing"], stdin=wire(rows))
    assert code == EXIT_ERROR and "no such field" in err


def test_fuzz_count_values(cli, table, scalar) -> None:
    values = [int(value) for value in fuzz_pool(SMALL_INT_SPEC)]
    rows = [{"a": values[index % len(values)]} for index in range(6)]
    code, out, err = cli("count", stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == len(rows)
    code, out, err = cli("count", ["a"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    expected: dict[int, int] = {}
    for row in rows:
        expected[row["a"]] = expected.get(row["a"], 0) + 1
    counts = table(out)
    assert {row["value"]: row["count"] for row in counts} == expected
    assert sum(row["count"] for row in counts) == len(rows)
    assert [row["count"] for row in counts] == sorted(
        [row["count"] for row in counts], reverse=True
    )
    code, out, _ = cli("count", ["--reverse", "a"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == list(reversed(counts))
    tokens = list(fuzz_pool(TOKEN_SPEC))[:4]
    token_rows = [{"name": token} for token in tokens]
    token_rows += [{"name": token.swapcase()} for token in tokens]
    code, out, _ = cli("count", ["--ignore-case", "name"], stdin=wire(token_rows))
    assert code == EXIT_SUCCESS
    expected_counts: dict[str, int] = {}
    for row in token_rows:
        key = row["name"].casefold()
        expected_counts[key] = expected_counts.get(key, 0) + 1
    assert {
        row["value"].casefold(): row["count"] for row in table(out)
    } == expected_counts
    code, out, _ = cli("count", stdin=wire([]))
    assert code == EXIT_SUCCESS and scalar(out) == 0
    code, _, err = cli("count", ["missing"], stdin=wire(rows))
    assert code == EXIT_ERROR and "no such field" in err


def test_fuzz_head_rows(cli, table) -> None:
    rows = [{"a": index} for index in range(6)]
    counts = sorted({int(value) for value in fuzz_pool(COUNT_SPEC)} | {0, 5, 8})
    for count in counts:
        code, out, err = cli("head", [str(count)], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == rows[:count]
        code, out, _ = cli("head", ["--reverse", str(count)], stdin=wire(rows))
        assert code == EXIT_SUCCESS and table(out) == list(reversed(rows[:count]))
    code, out, _ = cli("head", stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == rows
    code, out, _ = cli("head", ["3"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("head", ["-1"], stdin=wire(rows))
    assert code == EXIT_ERROR and "negative" in err


def test_fuzz_tail_rows(cli, table) -> None:
    rows = [{"a": index} for index in range(6)]
    counts = sorted({int(value) for value in fuzz_pool(COUNT_SPEC)} | {0, 5, 8})
    for count in counts:
        expected = rows[-count:] if count else []
        code, out, err = cli("tail", [str(count)], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected
        code, out, _ = cli("tail", ["--reverse", str(count)], stdin=wire(rows))
        assert code == EXIT_SUCCESS and table(out) == list(reversed(expected))
    code, out, _ = cli("tail", stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == rows
    code, out, _ = cli("tail", ["3"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("tail", ["-1"], stdin=wire(rows))
    assert code == EXIT_ERROR and "negative" in err


def test_fuzz_map_expressions(cli, table) -> None:
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    rows = [{"a": value} for value in values[:5]]
    for expression in fuzz_pool(MAP_SPEC):
        match = re.fullmatch(r"x = a ([+\-*]) (\d) \+ (\d)", expression)
        assert match is not None, expression
        op, middle, offset = match[1], int(match[2]), int(match[3])
        expected = [
            {
                "a": row["a"],
                "x": {
                    "+": row["a"] + middle,
                    "-": row["a"] - middle,
                    "*": row["a"] * middle,
                }[op]
                + offset,
            }
            for row in rows
        ]
        code, out, err = cli("map", [expression], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected
    for expression in fuzz_pool(MAP_BOOL_SPEC):
        match = re.fullmatch(r"flag = a (<|>|==|!=) (\d)", expression)
        assert match is not None, expression
        op, threshold = match[1], int(match[2])
        expected = [
            {"a": row["a"], "flag": compare(op, row["a"], threshold)} for row in rows
        ]
        code, out, err = cli("map", [expression], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected
        assert all(isinstance(row["flag"], bool) for row in table(out))
    code, out, err = cli("map", ["--as", "label", "a + 1"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"a": row["a"], "label": row["a"] + 1} for row in rows]
    code, out, _ = cli("map", ["x = 1"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("map", ["x = nope +"], stdin=wire(rows))
    assert code == EXIT_ERROR and err != ""


def test_fuzz_replace_literals(cli, table) -> None:
    texts = list(fuzz_pool(WORD_SPEC))[:3]
    for pair in fuzz_pool(REPLACE_SPEC):
        pattern, replacement = pair.split(":", 1)
        rows = [{"a": text, "b": text} for text in (*texts, pattern)]
        expected = [
            {
                "a": re.sub(pattern, replacement, row["a"]),
                "b": re.sub(pattern, replacement, row["b"]),
            }
            for row in rows
        ]
        code, out, err = cli("replace", [pattern, replacement], stdin=wire(rows))
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == expected
        code, out, _ = cli(
            "replace",
            [pattern, replacement, "--field", "a"],
            stdin=wire(rows),
        )
        assert code == EXIT_SUCCESS
        assert table(out) == [
            {"a": re.sub(pattern, replacement, row["a"]), "b": row["b"]} for row in rows
        ]
    pattern = texts[0]
    rows = [{"a": pattern.upper()}, {"a": "unrelated"}]
    expected = [
        {"a": re.sub(pattern, "z", row["a"], flags=re.IGNORECASE)} for row in rows
    ]
    code, out, _ = cli("replace", ["--ignore-case", pattern, "z"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and table(out) == expected
    code, out, _ = cli("replace", ["x", ""], stdin=wire([{"a": "xax"}]))
    assert code == EXIT_SUCCESS and table(out) == [{"a": "a"}]
    code, out, _ = cli("replace", ["x", "y"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("replace", ["(", "x"], stdin=wire(rows))
    assert code == EXIT_ERROR and "invalid pattern" in err


def test_fuzz_flatten_lists(cli, table) -> None:
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    picked = pick(values, 7)
    rows: list[dict[str, Any]] = [
        {"name": "first", "tags": picked[:2]},
        {"name": "second", "tags": []},
        {
            "name": "third",
            "tags": picked[2:5],
            "meta": {"x": picked[5], "y": picked[6]},
        },
        {"name": "fourth", "meta": {"x": picked[0]}},
    ]
    expected_tags = [
        {"name": "first", "tags": picked[0]},
        {"name": "first", "tags": picked[1]},
        {"name": "third", "tags": picked[2], "meta": rows[2]["meta"]},
        {"name": "third", "tags": picked[3], "meta": rows[2]["meta"]},
        {"name": "third", "tags": picked[4], "meta": rows[2]["meta"]},
        {"name": "fourth", "meta": rows[3]["meta"]},
    ]
    code, out, err = cli("flatten", ["tags"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected_tags
    expected_meta = []
    for row in rows:
        if "meta" in row:
            expanded = {key: value for key, value in row.items() if key != "meta"}
            for key, value in row["meta"].items():
                expanded[f"meta.{key}"] = value
            expected_meta.append(expanded)
        else:
            expected_meta.append(dict(row))
    code, out, err = cli("flatten", ["meta"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected_meta
    code, out, _ = cli("flatten", ["tags"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("flatten", ["missing"], stdin=wire(rows))
    assert code == EXIT_ERROR and "no such field" in err
    code, _, err = cli("flatten", stdin="#scalar\n5\n")
    assert code == EXIT_ERROR and "flatten expects" in err


def test_fuzz_join_tables(cli, table, tmp_path: Path) -> None:
    keys = [int(value) for value in fuzz_pool(SMALL_INT_SPEC)]
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    names = list(fuzz_pool(WORD_SPEC))
    key1, key2 = keys[0], keys[1 % len(keys)]
    left: list[dict[str, Any]] = [
        {"id": key1, "name": names[0], "name_right": "keep"},
        {"id": key2, "name": names[1]},
    ]
    right: list[dict[str, Any]] = [
        {"id": key1, "name": names[2 % len(names)], "score": values[0]},
        {"id": key1, "score": values[1 % len(values)]},
        {"id": key2, "name": names[3 % len(names)], "score": values[2 % len(values)]},
    ]
    right_path = tmp_path / "right.json"
    right_path.write_text(json.dumps(right), encoding="utf-8")
    expected: list[dict[str, Any]] = []
    for left_row in left:
        for right_row in right:
            if left_row["id"] == right_row["id"]:
                merged: dict[str, Any] = dict(left_row)
                merged["name_right2"] = right_row.get("name")
                merged["score"] = right_row.get("score")
                expected.append(merged)
    code, out, err = cli("join", [str(right_path), "--on", "id"], stdin=wire(left))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected
    case_left = [{"id": names[0].swapcase(), "v": 1}]
    case_right = [{"id": names[0], "score": values[0]}]
    case_path = tmp_path / "case.json"
    case_path.write_text(json.dumps(case_right), encoding="utf-8")
    code, out, err = cli(
        "join",
        ["--ignore-case", "--on", "id", str(case_path)],
        stdin=wire(case_left),
    )
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"id": names[0].swapcase(), "v": 1, "score": values[0]}]
    code, out, _ = cli("join", [str(right_path), "--on", "id"], stdin=wire([]))
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("join", ["--on", "missing", str(right_path)], stdin=wire(left))
    assert code == EXIT_ERROR and "left table" in err
    code, _, err = cli(
        "join", ["--on", "id", str(tmp_path / "missing.json")], stdin=wire(left)
    )
    assert code == EXIT_ERROR and err != ""


def test_fuzz_from_json(cli, table, scalar) -> None:
    values = [int(value) for value in fuzz_pool(INT_SPEC)]
    words = list(fuzz_pool(WORD_SPEC))
    tokens = list(fuzz_pool(TOKEN_SPEC))
    rows = [
        {
            "n": values[index % len(values)],
            "s": words[index % len(words)],
            "b": index % 2 == 0,
            "xs": [values[(index + 1) % len(values)], words[(index + 1) % len(words)]],
            "obj": {"k": tokens[index % len(tokens)]},
            "nil": None,
        }
        for index in range(3)
    ]
    code, out, err = cli("from-json", stdin=json.dumps(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows
    code, json_text, err = cli("to-json", stdin=out)
    assert code == EXIT_SUCCESS and err == ""
    code, out, err = cli("from-json", stdin=json_text)
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows
    for value in (values[0], words[0], True, False, None):
        code, out, err = cli("from-json", stdin=json.dumps(value))
        assert code == EXIT_SUCCESS and err == ""
        assert scalar(out) == value
    for bad in fuzz_pool(BAD_JSON_SPEC):
        code, _, err = cli("from-json", stdin=bad)
        assert code == EXIT_ERROR and "invalid JSON" in err
    code, _, err = cli("from-json", stdin="")
    assert code == EXIT_ERROR and "invalid JSON" in err


def test_fuzz_from_csv(cli, table) -> None:
    words = list(fuzz_pool(WORD_SPEC))
    cells = [
        words[0],
        "",
        "with,comma",
        f'say "hi"',
        words[1 % len(words)],
        " padded ",
        words[2 % len(words)],
        "x\ny",
        words[3 % len(words)],
        words[4 % len(words)],
        words[5 % len(words)],
        words[6 % len(words)],
    ]
    rows = [
        {"a": cells[index * 3], "b": cells[index * 3 + 1], "c": cells[index * 3 + 2]}
        for index in range(4)
    ]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(["a", "b", "c"])
    for row in rows:
        writer.writerow([row["a"], row["b"], row["c"]])
    code, out, err = cli("from-csv", stdin=buffer.getvalue())
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows
    code, csv_text, err = cli("to-csv", stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    code, out, err = cli("from-csv", stdin=csv_text)
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows
    code, out, _ = cli("from-csv", stdin="a,b\n1\n")
    assert code == EXIT_SUCCESS and table(out) == [{"a": "1", "b": ""}]
    code, out, _ = cli("from-csv", stdin="a,b\n")
    assert code == EXIT_SUCCESS and table(out) == []
    code, out, _ = cli("from-csv", stdin="")
    assert code == EXIT_SUCCESS and table(out) == []


def test_fuzz_read_lines(cli, table, scalar, tmp_path: Path) -> None:
    lines = list(fuzz_pool(WORD_SPEC))[:6]
    lines.insert(2, "")
    path = tmp_path / "lines.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    expected = [
        {"line": number, "text": text} for number, text in enumerate(lines, start=1)
    ]
    code, out, err = cli("read", [str(path)])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected
    code, out, err = cli("read", ["--string", str(path)])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == "\n".join(lines) + "\n"
    code, out, err = cli("read", ["--reverse", str(path)])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == list(reversed(expected))
    counts = sorted({int(value) for value in fuzz_pool(COUNT_SPEC)} | {0, 3, 7})
    for count in counts:
        code, out, _ = cli("read", ["--first", str(count), str(path)])
        assert code == EXIT_SUCCESS and table(out) == expected[:count]
        code, out, _ = cli("read", ["--last", str(count), str(path)])
        assert code == EXIT_SUCCESS
        assert table(out) == (expected[-count:] if count else [])
        code, out, _ = cli("read", ["--reverse", "--first", str(count), str(path)])
        assert code == EXIT_SUCCESS
        assert table(out) == list(reversed(expected))[:count]
    no_newline = tmp_path / "no-newline.txt"
    no_newline.write_text("alpha\nbeta", encoding="utf-8")
    code, out, _ = cli("read", ["--string", str(no_newline)])
    assert code == EXIT_SUCCESS and scalar(out) == "alpha\nbeta"
    code, _, err = cli("read", ["--first", "1", "--last", "1", str(path)])
    assert code == EXIT_ERROR and "cannot be combined" in err
    code, _, err = cli("read", ["--first", "-1", str(path)])
    assert code == EXIT_ERROR and "negative" in err
    code, _, err = cli("read", [str(tmp_path / "missing.txt")])
    assert code == EXIT_ERROR and err != ""


def test_fuzz_search_literal(cli, table, tmp_path: Path) -> None:
    words = list(fuzz_pool(WORD_SPEC))
    lines = [
        words[0],
        words[1 % len(words)],
        words[0] + words[1 % len(words)],
        f"{words[2 % len(words)]} {words[3 % len(words)]}",
        words[4 % len(words)],
    ]
    path = tmp_path / "search.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for pattern in fuzz_pool(SEARCH_PATTERN_SPEC):
        expected = []
        for number, line in enumerate(lines, start=1):
            match = re.search(pattern, line)
            if match:
                expected.append(
                    {
                        "file": str(path),
                        "line": number,
                        "column": match.start() + 1,
                        "text": line,
                    }
                )
        code, out, err = cli("search", [pattern, str(path)])
        assert err == ""
        assert code == (EXIT_SUCCESS if expected else EXIT_FAILURE)
        assert table(out) == expected
    for word in words[:4]:
        expected = []
        for number, line in enumerate(lines, start=1):
            column = line.find(word)
            if column != -1:
                expected.append(
                    {
                        "file": str(path),
                        "line": number,
                        "column": column + 1,
                        "text": line,
                    }
                )
        code, out, err = cli("search", ["--literal", word, str(path)])
        assert err == ""
        assert code == (EXIT_SUCCESS if expected else EXIT_FAILURE)
        assert table(out) == expected
    upper = words[0].upper()
    expected = []
    for number, line in enumerate(lines, start=1):
        match = re.search(re.escape(upper), line, flags=re.IGNORECASE)
        if match:
            expected.append(
                {
                    "file": str(path),
                    "line": number,
                    "column": match.start() + 1,
                    "text": line,
                }
            )
    code, out, err = cli("search", ["--ignore-case", upper, str(path)])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == expected
    tree = tmp_path / "tree"
    (tree / "sub").mkdir(parents=True)
    (tree / "a.txt").write_text("12345 !!!\n", encoding="utf-8")
    (tree / "b.txt").write_text(f"{words[0]}\n", encoding="utf-8")
    (tree / "sub" / "c.txt").write_text(f"x {words[0]} y\n", encoding="utf-8")
    code, out, err = cli("search", ["--recursive", "--literal", words[0], str(tree)])
    assert code == EXIT_SUCCESS and err == ""
    expected = [
        {
            "file": str(tree / "b.txt"),
            "line": 1,
            "column": 1,
            "text": words[0],
        },
        {
            "file": str(tree / "sub" / "c.txt"),
            "line": 1,
            "column": 3,
            "text": f"x {words[0]} y",
        },
    ]
    assert table(out) == expected
    code, out, _ = cli("search", ["zzzz-no-match", str(path)])
    assert code == EXIT_FAILURE and table(out) == []
    code, _, err = cli("search", ["[", str(path)])
    assert code == EXIT_ERROR and "invalid pattern" in err
    code, _, err = cli("search", [])
    assert code == EXIT_ERROR and "missing pattern" in err
