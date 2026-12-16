#!/usr/bin/env python3
"""seq — emit a sequence of numbers as a table.

Emits {value} records for the inclusive numeric sequence. Usage is
seq LAST, seq FIRST LAST, or seq FIRST STEP LAST; integers stay
integers and decimal values work too. Example: seq 1 2 9
"""

from __future__ import annotations

import math
import re
from . import utils

SCHEMA = [
    ("value", "number", "sequence value"),
]


def _number(text: str) -> int | float:
    cleaned = text.strip()
    if re.fullmatch(r"[+-]?\d+", cleaned):
        return int(cleaned)
    try:
        return float(cleaned)
    except ValueError as exc:
        raise utils.DataError(f"not a number: {text}") from exc


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument(
        "numbers", nargs="+", help="LAST, FIRST LAST, or FIRST STEP LAST"
    )
    args = parser.parse_args()
    if len(args.numbers) > 3:
        raise utils.DataError("seq takes one to three numbers")
    values = [_number(text) for text in args.numbers]
    if len(values) == 1:
        first, step, last = 1, 1, values[0]
    elif len(values) == 2:
        first, step, last = values[0], 1, values[1]
    else:
        first, step, last = values[0], values[1], values[2]
    if step == 0:
        raise utils.DataError("step must not be zero")
    result: list[int | float] = []
    if isinstance(first, int) and isinstance(step, int) and isinstance(last, int):
        stop = last + 1 if step > 0 else last - 1
        result = list(range(first, stop, step))
    else:
        f, s, end = float(first), float(step), float(last)
        if (s > 0 and f <= end) or (s < 0 and f >= end):
            count = int(math.floor((end - f) / s + 1e-9))
            if count >= 0:
                result = [f + index * s for index in range(count + 1)]
    rows = [{"value": value} for value in result]
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
