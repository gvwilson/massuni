#!/usr/bin/env python3
"""count — count rows, or count each distinct value of a field.

With no arguments, emits the number of input rows as a scalar. With a
field name, emits one {value, count} record per distinct value, most
frequent first. Example: search pattern file | count
"""

from __future__ import annotations

from typing import Any

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("field", nargs="?", help="field whose distinct values to count")
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    if args.field is None:
        total = len(rows)
        if args.schema:
            utils.emit_schema(total, quiet=args.quiet, human=args.human)
            return utils.EXIT_SUCCESS
        utils.emit(total, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if rows and args.field not in utils.columns_of(rows):
        raise utils.DataError(f"no such field: {args.field}")
    counts: dict[object, int] = {}
    values: dict[object, object] = {}
    for row in rows:
        value = row.get(args.field)
        key = utils.freeze_value(value, args.ignore_case)
        if key not in counts:
            counts[key] = 0
            values[key] = value
        counts[key] += 1
    out: list[dict[str, Any]] = [
        {"value": values[key], "count": count} for key, count in counts.items()
    ]
    out.sort(
        key=lambda record: (
            -int(record["count"]),
            utils.format_value(record["value"]).casefold()
            if args.ignore_case
            else utils.format_value(record["value"]),
        )
    )
    out = utils.maybe_reverse(out, args.reverse)
    if args.schema:
        utils.emit_schema(out, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(out, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
