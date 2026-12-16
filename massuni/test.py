#!/usr/bin/env python3
"""test — evaluate a file, string, or numeric condition.

Replaces the shell test/[ program. Supports -e -f -d -L -h -r -w -x -s
for paths, -z and -n for strings, = and != for strings, -eq -ne -lt
-le -gt -ge for numbers, and !, -a/--and, -o/--or with parentheses.
Exits 0 when true and 1 when false; produces no output.
Example: test -f notes.txt
"""

from __future__ import annotations

import os
import sys
from . import utils

_SHARED_FLAGS = {
    "--recursive",
    "--ignore-case",
    "--reverse",
    "--human",
    "--quiet",
    "--force",
    "--interactive",
}

_BINARY_OPS = {
    "=",
    "==",
    "!=",
    "<",
    ">",
    "-eq",
    "-ne",
    "-lt",
    "-le",
    "-gt",
    "-ge",
}


def _unary(op: str, operand: str) -> bool:
    if op == "-z":
        return len(operand) == 0
    if op == "-n":
        return len(operand) > 0
    if op == "-e":
        return os.path.exists(operand)
    if op == "-f":
        return os.path.isfile(operand)
    if op == "-d":
        return os.path.isdir(operand)
    if op in ("-L", "-h"):
        return os.path.islink(operand)
    if op == "-r":
        return os.access(operand, os.R_OK)
    if op == "-w":
        return os.access(operand, os.W_OK)
    if op == "-x":
        return os.access(operand, os.X_OK)
    if op == "-s":
        try:
            return os.path.getsize(operand) > 0
        except OSError:
            return False
    raise utils.DataError(f"unknown operator: {op}")


_UNARY_OPS = {"-z", "-n", "-e", "-f", "-d", "-L", "-h", "-r", "-w", "-x", "-s"}


def _compare(op: str, left: str, right: str) -> bool:
    if op in ("=", "=="):
        return left == right
    if op == "!=":
        return left != right
    if op == "<":
        return left < right
    if op == ">":
        return left > right
    try:
        a = float(left)
        b = float(right)
    except ValueError as exc:
        raise utils.DataError(f"non-numeric operand in {op} comparison") from exc
    if op == "-eq":
        return a == b
    if op == "-ne":
        return a != b
    if op == "-lt":
        return a < b
    if op == "-le":
        return a <= b
    if op == "-gt":
        return a > b
    if op == "-ge":
        return a >= b
    raise utils.DataError(f"unknown operator: {op}")


class _TestParser:
    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> str | None:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise utils.DataError("incomplete test expression")
        self.pos += 1
        return token

    def parse_or(self) -> bool:
        value = self.parse_and()
        while self.peek() in ("-o", "--or"):
            self.take()
            right = self.parse_and()
            value = value or right
        return value

    def parse_and(self) -> bool:
        value = self.parse_not()
        while self.peek() in ("-a", "--and"):
            self.take()
            right = self.parse_not()
            value = value and right
        return value

    def parse_not(self) -> bool:
        if self.peek() == "!":
            self.take()
            return not self.parse_not()
        return self.parse_comparison()

    def parse_comparison(self) -> bool:
        left = self.parse_primary()
        op = self.peek()
        if isinstance(left, bool):
            return left
        if op in _BINARY_OPS:
            self.take()
            right = self.parse_primary()
            if isinstance(right, bool):
                raise utils.DataError(f"expected a value after {op}")
            return _compare(op, left, right)
        return len(left) > 0

    def parse_primary(self) -> str | bool:
        token = self.take()
        if token == "(":
            value = self.parse_or()
            if self.take() != ")":
                raise utils.DataError("missing closing parenthesis in test expression")
            return value
        if token in _UNARY_OPS:
            operand = self.take()
            return _unary(token, operand)
        return token


def _main() -> int:
    raw = list(sys.argv[1:])
    if "--help" in raw:
        print(__doc__)
        return utils.EXIT_SUCCESS
    if "--version" in raw:
        print(f"test {utils.VERSION}")
        return utils.EXIT_SUCCESS
    tokens = [token for token in raw if token not in _SHARED_FLAGS]
    if not tokens:
        raise utils.DataError("missing test expression")
    parser = _TestParser(tokens)
    result = parser.parse_or()
    if parser.peek() is not None:
        raise utils.DataError(f"unexpected token in test expression: {parser.peek()}")
    return utils.EXIT_SUCCESS if result else utils.EXIT_FAILURE


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
