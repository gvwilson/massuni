#!/usr/bin/env python3
"""Shared helpers for the massuni tool suite.

Provides the typed-data wire protocol (a `#table` or `#scalar` indicator
line followed by JSON), the common command-line flags, human table
rendering and serializers, the small expression language used by
`filter`/`map`/`calc`/`expr`, schema tables, and error handling.
"""

from __future__ import annotations

import argparse
import ast
import bz2
import csv
import datetime
import functools
import gzip
import io
import json
import lzma
import os
import re
import subprocess
import sys
from typing import Any, Callable, Sequence

from . import __version__ as VERSION

BYTE_FIELDS = frozenset({"size", "used", "available", "bytes", "total", "free"})

# Exit statuses shared by all tools.
EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EXIT_ERROR = 2
EXIT_TIMEOUT = 124
EXIT_INTERRUPTED = 130
EXIT_SIGNAL_BASE = 128


class ToolError(Exception):
    """An expected, user-facing error."""


class DataError(ToolError):
    """Input was not the typed data a tool expected."""


class ExpressionError(ToolError):
    """An expression could not be parsed or evaluated."""


# ---------------------------------------------------------------------------
# Typed data and the wire protocol
# ---------------------------------------------------------------------------


def is_table(value: Any) -> bool:
    """Return true when value is a table (a list of record dicts)."""
    return isinstance(value, list) and all(isinstance(row, dict) for row in value)


def kind_of(value: Any) -> str:
    """Return 'table' or 'scalar' for a typed value."""
    return "table" if is_table(value) else "scalar"


def encode_data(value: Any) -> str:
    """Encode a value as typed wire data."""
    body = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return f"#{kind_of(value)}\n{body}\n"


def parse_data(text: str) -> Any:
    """Parse typed wire data (or plain JSON) into a value."""
    if not text.strip():
        return []
    first, _, rest = text.partition("\n")
    header = first.strip()
    if header in ("#table", "#scalar"):
        payload = rest if rest.strip() else "[]"
        try:
            value = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise DataError(f"invalid data after {header}: {exc}") from exc
        if header == "#table" and not isinstance(value, list):
            raise DataError("a #table payload must be a JSON array")
        return value
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise DataError(
            "input is not typed data (expected a #table or #scalar header, or JSON)"
        ) from exc


def read_stdin() -> Any:
    """Read typed data from standard input."""
    return parse_data(sys.stdin.read())


def as_rows(data: Any) -> list[dict[str, Any]]:
    """Require typed data to be a table of records and return its rows."""
    if is_table(data):
        return data
    if isinstance(data, dict):
        return [data]
    raise DataError("expected a table of records on input")


def load_data_file(path: str) -> Any:
    """Read typed data from a file (wire format, JSON, or CSV)."""
    if path == "-":
        return read_stdin()
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    try:
        return parse_data(text)
    except DataError as original:
        try:
            rows = parse_csv_text(text)
        except Exception:
            raise original
        if rows or text.strip() == "":
            return rows
        raise original


def read_file_text(path: str) -> str:
    """Read a text file, transparently decompressing gzip, bzip2, or xz data."""
    with open(path, "rb") as handle:
        raw = handle.read()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    elif raw.startswith(b"BZh"):
        raw = bz2.decompress(raw)
    elif raw.startswith(b"\xfd7zXZ\x00"):
        raw = lzma.decompress(raw)
    return raw.decode("utf-8", errors="replace")


def read_text_input(path: str | None) -> str:
    """Read raw text from a file path, or from stdin when path is None or '-'."""
    if path is None or path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def unwrap_text(text: str) -> str:
    """Extract text from typed input when it is a scalar string or line records."""
    if not text.lstrip().startswith(("#table", "#scalar")):
        return text
    try:
        data = parse_data(text)
    except DataError:
        return text
    if isinstance(data, str):
        return data
    if (
        isinstance(data, list)
        and data
        and all(isinstance(row, dict) and "text" in row for row in data)
    ):
        return "\n".join(format_value(row.get("text")) for row in data)
    return text


# ---------------------------------------------------------------------------
# Display and serializers
# ---------------------------------------------------------------------------


def human_bytes(value: float | int) -> str:
    """Format a byte count in human-readable units."""
    number = float(value)
    sign = "-" if number < 0 else ""
    number = abs(number)
    if number < 1024:
        return f"{sign}{int(number)}B"
    for unit in ("K", "M", "G", "T", "P", "E"):
        number /= 1024.0
        if number < 1024 or unit == "E":
            return f"{sign}{number:.1f}{unit}"
    return f"{sign}{number:.1f}E"


def format_value(value: Any, *, field: str | None = None, human: bool = False) -> str:
    """Format one scalar cell as text."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if human and field in BYTE_FIELDS:
            return human_bytes(value)
        return str(value)
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def format_cell(value: Any, field: str | None = None, human: bool = False) -> str:
    text = format_value(value, field=field, human=human)
    return text.replace("\r", "").replace("\n", "\\n").replace("\t", " ")


def columns_of(rows: Sequence[dict[str, Any]]) -> list[str]:
    """Return the field names in first-seen order."""
    columns: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                columns.append(key)
    return columns


def render_table(rows: Sequence[dict[str, Any]], *, human: bool = False) -> str:
    """Render a table as aligned text for people."""
    if not rows:
        return "(no rows)"
    columns = columns_of(rows)
    if not columns:
        return "(empty rows)"
    cells = [[format_cell(row.get(col), col, human) for col in columns] for row in rows]
    numeric: list[bool] = []
    for col in columns:
        values = [row.get(col) for row in rows if row.get(col) is not None]
        numeric.append(
            bool(values)
            and all(
                isinstance(v, (int, float)) and not isinstance(v, bool) for v in values
            )
        )
    widths: list[int] = []
    for index, col in enumerate(columns):
        width = len(col)
        for row_cells in cells:
            width = max(width, len(row_cells[index]))
        widths.append(width)
    lines = ["  ".join(col.ljust(widths[i]) for i, col in enumerate(columns)).rstrip()]
    lines.append("  ".join("-" * width for width in widths))
    for row_cells in cells:
        parts: list[str] = []
        for index, text in enumerate(row_cells):
            if numeric[index]:
                parts.append(text.rjust(widths[index]))
            else:
                parts.append(text.ljust(widths[index]))
        lines.append("  ".join(parts).rstrip())
    return "\n".join(lines)


def render_scalar(value: Any) -> str:
    """Render a scalar for people."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(value, ensure_ascii=False, indent=2)


def render(value: Any, *, human: bool = False) -> str:
    """Render any typed value for people."""
    if is_table(value):
        return render_table(value, human=human)
    return render_scalar(value)


def to_json_text(value: Any) -> str:
    """Serialize typed data as pretty JSON text."""
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def to_csv_text(value: Any) -> str:
    """Serialize typed data as CSV text."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    if is_table(value):
        if not value:
            return ""
        columns = columns_of(value)
        writer.writerow(columns)
        for row in value:
            writer.writerow([format_value(row.get(col)) for col in columns])
    elif isinstance(value, dict):
        columns = list(value.keys())
        writer.writerow(columns)
        writer.writerow([format_value(value.get(col)) for col in columns])
    else:
        writer.writerow([format_value(value)])
    return out.getvalue()


def to_plain_text(value: Any, *, field: str | None = None) -> str:
    """Serialize typed data as one field value per line."""
    if is_table(value):
        rows = value
        columns = columns_of(rows)
        if field is None:
            if len(columns) == 1:
                field = columns[0]
            elif not columns:
                return ""
            else:
                raise DataError(
                    "to-plain needs --field when the table has more than one field"
                )
        elif columns and field not in columns:
            raise DataError(f"no such field: {field}")
        return "".join(format_value(row.get(field)) + "\n" for row in rows)
    text = format_value(value)
    return text + ("" if text.endswith("\n") else "\n")


def parse_csv_text(text: str) -> list[dict[str, Any]]:
    """Parse CSV text with a header row into a table of string records."""
    reader = csv.reader(io.StringIO(text))
    rows = [row for row in reader if row]
    if not rows:
        return []
    header = rows[0]
    records: list[dict[str, Any]] = []
    for row in rows[1:]:
        record: dict[str, Any] = {}
        for index, name in enumerate(header):
            record[name] = row[index] if index < len(row) else ""
        records.append(record)
    return records


# ---------------------------------------------------------------------------
# Emitting results and common flags
# ---------------------------------------------------------------------------


def emit(value: Any, *, quiet: bool = False, human: bool = False) -> None:
    """Write typed data to stdout (wire format when piped, table on a terminal)."""
    if quiet:
        return
    if sys.stdout.isatty():
        sys.stdout.write(render(value, human=human) + "\n")
    else:
        sys.stdout.write(encode_data(value))


def parser(description: str | None = None) -> argparse.ArgumentParser:
    """Create an argument parser carrying the shared flags."""
    argument_parser = argparse.ArgumentParser(
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    argument_parser.add_argument(
        "--recursive", action="store_true", help="descend into directories"
    )
    argument_parser.add_argument(
        "--ignore-case",
        dest="ignore_case",
        action="store_true",
        help="compare text case-insensitively",
    )
    argument_parser.add_argument(
        "--reverse", action="store_true", help="reverse the order of output rows"
    )
    argument_parser.add_argument(
        "--human",
        action="store_true",
        help="render byte quantities in human-readable units",
    )
    argument_parser.add_argument(
        "--quiet", action="store_true", help="suppress normal output"
    )
    argument_parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite or ignore missing targets without complaint",
    )
    argument_parser.add_argument(
        "--interactive",
        action="store_true",
        help="ask before each destructive or overwriting action",
    )
    argument_parser.add_argument(
        "--because",
        metavar="TEXT",
        help="record why this command is in the pipeline (ignored)",
    )
    argument_parser.add_argument(
        "--version", action="version", version=f"%(prog)s {VERSION}"
    )
    return argument_parser


def strip_because(argv: Sequence[str]) -> list[str]:
    """Remove --because TEXT / --because=TEXT annotations from argv."""
    kept: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--because":
            if index + 1 >= len(argv):
                raise DataError("--because requires an argument")
            index += 2
            continue
        if token.startswith("--because="):
            index += 1
            continue
        kept.append(token)
        index += 1
    return kept


class _SchemaAction(argparse.Action):
    """Immediately emit a fixed schema table and exit successfully."""

    def __init__(
        self, option_strings: Sequence[str], dest: str, schema: Any, **kwargs: Any
    ) -> None:
        super().__init__(option_strings, dest, nargs=0, **kwargs)
        self.schema = schema

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        emit(
            self.schema,
            quiet=bool(getattr(namespace, "quiet", False)),
            human=bool(getattr(namespace, "human", False)),
        )
        parser.exit(EXIT_SUCCESS)


def add_schema_flag(
    argument_parser: argparse.ArgumentParser, schema: Any = None
) -> None:
    """Add the shared --schema option to a parser."""
    if schema is None:
        argument_parser.add_argument(
            "--schema",
            action="store_true",
            help="emit the schema of the table this tool produces",
        )
    else:
        argument_parser.add_argument(
            "--schema",
            action=_SchemaAction,
            schema=schema,
            help="emit the schema of the table this tool produces",
        )


def schema_rows(spec: Sequence[tuple[str, str, str]]) -> list[dict[str, str]]:
    """Build a schema table from (field, type, description) triples."""
    return [
        {"field": field, "type": field_type, "description": description}
        for field, field_type, description in spec
    ]


def scalar_schema(type_name: str, description: str = "scalar") -> list[dict[str, Any]]:
    """Build a one-row schema describing a scalar value."""
    return [{"field": None, "type": type_name, "description": description}]


def _value_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _merge_types(types: set[str]) -> str:
    non_null = types - {"null"}
    if not non_null:
        return "null"
    if len(non_null) == 1:
        return next(iter(non_null))
    if non_null <= {"integer", "number"}:
        return "number"
    return "mixed"


def infer_schema(value: Any) -> list[dict[str, Any]]:
    """Infer a schema table from a typed value."""
    if is_table(value):
        if not value:
            return []
        rows: list[dict[str, Any]] = []
        for field in columns_of(value):
            types = {_value_type(row[field]) for row in value if field in row}
            rows.append(
                {"field": field, "type": _merge_types(types), "description": ""}
            )
        return rows
    return scalar_schema(_value_type(value))


def emit_schema(value: Any, *, quiet: bool = False, human: bool = False) -> None:
    """Emit the inferred schema of a typed value."""
    emit(infer_schema(value), quiet=quiet, human=human)


def run_tool(main: Callable[[], int | None]) -> None:
    """Run a tool's main function with uniform error and exit handling."""
    prog = os.path.basename(sys.argv[0])
    try:
        code = main()
    except BrokenPipeError:
        try:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        except OSError:
            pass
        raise SystemExit(EXIT_SUCCESS)
    except KeyboardInterrupt:
        raise SystemExit(EXIT_INTERRUPTED)
    except ToolError as exc:
        print(f"{prog}: {exc}", file=sys.stderr)
        raise SystemExit(EXIT_ERROR)
    except OSError as exc:
        detail = exc.strerror or str(exc)
        if exc.filename:
            detail = f"{detail}: {exc.filename}"
        print(f"{prog}: {detail}", file=sys.stderr)
        raise SystemExit(EXIT_ERROR)
    raise SystemExit(EXIT_SUCCESS if code is None else code)


def entry_point(fn: Callable[[], int | None]) -> Callable[[], None]:
    """Wrap a tool's main function for console-script and module entry."""

    @functools.wraps(fn)
    def wrapped() -> None:
        run_tool(fn)

    return wrapped


# ---------------------------------------------------------------------------
# Expression language
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(
    r"""
    (?P<space>\s+)
  | (?P<number>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<string>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")
  | (?P<ident>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)
  | (?P<op>==|!=|<=|>=|\*\*|//|&&|\|\||[<>+\-*/%(),!])
    """,
    re.VERBOSE,
)


def tokenize(expression: str) -> list[tuple[str, Any]]:
    tokens: list[tuple[str, Any]] = []
    pos = 0
    while pos < len(expression):
        match = _TOKEN_RE.match(expression, pos)
        if not match:
            raise ExpressionError(
                f"unexpected character {expression[pos]!r} in expression"
            )
        pos = match.end()
        kind = match.lastgroup or ""
        text = match.group()
        if kind == "space":
            continue
        if kind == "number":
            value: Any = float(text) if any(ch in text for ch in ".eE") else int(text)
            tokens.append(("number", value))
        elif kind == "string":
            try:
                tokens.append(("string", ast.literal_eval(text)))
            except (SyntaxError, ValueError) as exc:
                raise ExpressionError(f"bad string literal {text}") from exc
        else:
            tokens.append((kind, text))
    return tokens


def truthy(value: Any) -> bool:
    """Return the boolean meaning of an expression result."""
    return bool(value)


class _ExprParser:
    def __init__(
        self,
        tokens: list[tuple[str, Any]],
        record: dict[str, Any] | None,
        ignore_case: bool,
    ) -> None:
        self.tokens = tokens
        self.pos = 0
        self.record = record
        self.ignore_case = ignore_case

    def peek(self) -> tuple[str, Any] | None:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def advance(self) -> tuple[str, Any]:
        token = self.peek()
        if token is None:
            raise ExpressionError("unexpected end of expression")
        self.pos += 1
        return token

    def accept(self, value: str) -> bool:
        token = self.peek()
        if token is not None and token[1] == value and token[0] in ("op", "ident"):
            self.pos += 1
            return True
        return False

    def parse_or(self) -> Any:
        value = self.parse_and()
        while self.accept("or") or self.accept("||"):
            right = self.parse_and()
            value = truthy(value) or truthy(right)
        return value

    def parse_and(self) -> Any:
        value = self.parse_not()
        while self.accept("and") or self.accept("&&"):
            right = self.parse_not()
            value = truthy(value) and truthy(right)
        return value

    def parse_not(self) -> Any:
        if self.accept("not") or self.accept("!"):
            return not truthy(self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self) -> Any:
        left = self.parse_additive()
        while True:
            token = self.peek()
            if (
                token is None
                or token[0] != "op"
                or token[1] not in ("==", "!=", "<", "<=", ">", ">=")
            ):
                return left
            op = self.advance()[1]
            right = self.parse_additive()
            left = self.compare(op, left, right)

    def parse_additive(self) -> Any:
        left = self.parse_multiplicative()
        while True:
            if self.accept("+"):
                right = self.parse_multiplicative()
                left = self.add(left, right)
            elif self.accept("-"):
                right = self.parse_multiplicative()
                left = self.arith("-", left, right, lambda a, b: a - b)
            else:
                return left

    def parse_multiplicative(self) -> Any:
        left = self.parse_unary()
        while True:
            if self.accept("*"):
                right = self.parse_unary()
                left = self.arith("*", left, right, lambda a, b: a * b)
            elif self.accept("/"):
                right = self.parse_unary()
                left = self.arith("/", left, right, lambda a, b: a / b)
            elif self.accept("//"):
                right = self.parse_unary()
                left = self.arith("//", left, right, lambda a, b: a // b)
            elif self.accept("%"):
                right = self.parse_unary()
                left = self.arith("%", left, right, lambda a, b: a % b)
            else:
                return left

    def parse_unary(self) -> Any:
        if self.accept("-"):
            value = self.parse_unary()
            return -self.number("-", value)
        if self.accept("+"):
            value = self.parse_unary()
            return self.number("+", value)
        return self.parse_power()

    def parse_power(self) -> Any:
        base = self.parse_primary()
        if self.accept("**"):
            exponent = self.parse_unary()
            result = self.arith("**", base, exponent, lambda a, b: a**b)
            if isinstance(result, complex):
                raise ExpressionError(
                    "cannot raise a negative number to a fractional power"
                )
            return result
        return base

    def parse_primary(self) -> Any:
        kind, value = self.advance()
        if kind in ("number", "string"):
            return value
        if kind == "op" and value == "(":
            inner = self.parse_or()
            if not self.accept(")"):
                raise ExpressionError("missing closing parenthesis")
            return inner
        if kind == "ident":
            lower = value.lower()
            if lower == "true":
                return True
            if lower == "false":
                return False
            if lower == "null":
                return None
            if self.record is None:
                raise ExpressionError(f"unknown identifier {value!r}")
            current: Any = self.record
            for part in value.split("."):
                if isinstance(current, dict) and part in current:
                    current = current[part]
                else:
                    return None
            return current
        raise ExpressionError(f"unexpected token {value!r}")

    def compare(self, op: str, left: Any, right: Any) -> bool:
        if isinstance(left, str) and isinstance(right, str) and self.ignore_case:
            left = left.casefold()
            right = right.casefold()
        if op == "==":
            return left == right
        if op == "!=":
            return left != right
        if left is None or right is None:
            return False
        if isinstance(left, str) != isinstance(right, str):
            if isinstance(left, (int, float)) and not isinstance(left, bool):
                try:
                    right = (
                        float(right)
                        if isinstance(right, str) and "." in right
                        else int(str(right))
                    )
                except ValueError:
                    return False
            elif isinstance(right, (int, float)) and not isinstance(right, bool):
                try:
                    left = (
                        float(left)
                        if isinstance(left, str) and "." in left
                        else int(str(left))
                    )
                except ValueError:
                    return False
        try:
            if op == "<":
                return left < right
            if op == "<=":
                return left <= right
            if op == ">":
                return left > right
            if op == ">=":
                return left >= right
        except TypeError:
            return False
        return False

    def add(self, left: Any, right: Any) -> Any:
        if isinstance(left, str) and isinstance(right, str):
            return left + right
        return self.arith("+", left, right, lambda a, b: a + b)

    @staticmethod
    def number(op: str, value: Any) -> int | float:
        if isinstance(value, bool):
            raise ExpressionError(f"operator {op!r} requires a number, got {value!r}")
        if isinstance(value, (int, float)):
            return value
        if isinstance(value, str):
            text = value.strip()
            try:
                if any(ch in text for ch in ".eE"):
                    return float(text)
                return int(text)
            except ValueError:
                pass
        raise ExpressionError(f"operator {op!r} requires a number, got {value!r}")

    def arith(
        self, op: str, left: Any, right: Any, func: Callable[[Any, Any], Any]
    ) -> Any:
        left = self.number(op, left)
        right = self.number(op, right)
        try:
            return func(left, right)
        except ZeroDivisionError as exc:
            raise ExpressionError("division by zero") from exc
        except OverflowError as exc:
            raise ExpressionError(f"numeric overflow in {op!r}") from exc
        except (TypeError, ValueError) as exc:
            raise ExpressionError(f"invalid operands for {op!r}") from exc


def eval_expr(
    expression: str,
    record: dict[str, Any] | None = None,
    *,
    ignore_case: bool = False,
) -> Any:
    """Evaluate an expression, optionally against a record's fields."""
    tokens = tokenize(expression)
    if not tokens:
        raise ExpressionError("empty expression")
    parser_ = _ExprParser(tokens, record, ignore_case)
    value = parser_.parse_or()
    remaining = parser_.peek()
    if remaining is not None:
        raise ExpressionError(f"unexpected token {remaining[1]!r}")
    return value


# ---------------------------------------------------------------------------
# Small filesystem / process helpers
# ---------------------------------------------------------------------------


def iso_time(epoch: float) -> str:
    """Format an epoch time as an ISO 8601 UTC timestamp."""
    return datetime.datetime.fromtimestamp(epoch, tz=datetime.timezone.utc).isoformat(
        timespec="seconds"
    )


def run_command(argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run an external system command and return its captured result."""
    try:
        return subprocess.run(
            list(argv),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ToolError(f"required command not found: {argv[0]}") from exc


def confirm(prompt: str) -> bool:
    """Ask the user a yes/no question on the terminal."""
    sys.stderr.write(prompt + " [y/N] ")
    sys.stderr.flush()
    line = sys.stdin.readline()
    return line.strip().lower() in ("y", "yes")


def maybe_reverse(rows: list[Any], reverse: bool) -> list[Any]:
    """Reverse a row list when --reverse was given."""
    return list(reversed(rows)) if reverse else rows


def safe_extract_path(dest: str, name: str) -> str:
    """Resolve an archive member under dest, refusing path traversal."""
    dest_real = os.path.realpath(dest)
    target = os.path.realpath(os.path.join(dest_real, name))
    if target != dest_real and not target.startswith(dest_real + os.sep):
        raise ToolError(f"refusing unsafe archive member: {name}")
    return target


def split_names(values: Sequence[str]) -> list[str]:
    """Split comma-separated name arguments into a flat list of names."""
    names: list[str] = []
    for value in values:
        for piece in value.split(","):
            name = piece.strip()
            if name:
                names.append(name)
    return names


def freeze_value(value: Any, ignore_case: bool = False) -> Any:
    """Turn a JSON-ish value into a hashable key for grouping and comparison."""
    if isinstance(value, dict):
        return (
            "dict",
            tuple(
                (str(key), freeze_value(item, ignore_case))
                for key, item in sorted(value.items())
            ),
        )
    if isinstance(value, list):
        return ("list", tuple(freeze_value(item, ignore_case) for item in value))
    if isinstance(value, str) and ignore_case:
        return ("str", value.casefold())
    if isinstance(value, bool):
        return ("bool", value)
    if isinstance(value, (int, float)):
        return ("number", value)
    if isinstance(value, str):
        return ("str", value)
    if value is None:
        return ("null", None)
    return (type(value).__name__, value)


def process_rows() -> list[dict[str, Any]]:
    """Return the current process table as records."""
    proc = run_command(["ps", "-axo", "pid=,ppid=,user=,pcpu=,pmem=,command="])
    if proc.returncode != 0:
        raise ToolError(proc.stderr.strip() or "ps failed")
    rows: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        try:
            pid = int(parts[0])
            ppid = int(parts[1])
            cpu = float(parts[3])
            mem = float(parts[4])
        except ValueError:
            continue
        rows.append(
            {
                "pid": pid,
                "ppid": ppid,
                "user": parts[2],
                "cpu": cpu,
                "mem": mem,
                "command": parts[5].strip(),
            }
        )
    return rows


def numeric_values(rows: Sequence[dict[str, Any]], field: str) -> list[int | float]:
    """Extract a field's numeric values from rows, skipping empty values."""
    if rows and field not in columns_of(rows):
        raise DataError(f"no such field: {field}")
    values: list[int | float] = []
    for row in rows:
        value = row.get(field)
        if value is None or value == "":
            continue
        if isinstance(value, bool):
            raise DataError(f"field {field!r} contains a non-numeric value: {value!r}")
        if isinstance(value, (int, float)):
            values.append(value)
        elif isinstance(value, str):
            text = value.strip()
            try:
                if any(ch in text for ch in ".eE"):
                    values.append(float(text))
                else:
                    values.append(int(text))
            except ValueError as exc:
                raise DataError(
                    f"field {field!r} contains a non-numeric value: {value!r}"
                ) from exc
        else:
            raise DataError(f"field {field!r} contains a non-numeric value: {value!r}")
    return values
