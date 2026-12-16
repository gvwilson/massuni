#!/usr/bin/env python3
"""sort — sort rows of a typed table by named fields.

Reads a table on stdin and emits rows ordered by the given fields.
Use --numeric to compare values as numbers and --reverse to sort
descending. Example: processes | sort cpu --numeric --reverse
"""

from __future__ import annotations

from . import utils


def _sort_key(value: object, numeric: bool, ignore_case: bool) -> tuple[int, object]:
    if numeric:
        if value is None or isinstance(value, bool) or value == "":
            return (1, 0.0)
        if isinstance(value, (int, float)):
            return (0, float(value))
        if isinstance(value, str):
            try:
                return (0, float(value))
            except ValueError:
                return (1, 0.0)
        return (1, 0.0)
    if value is None:
        return (4, 0.0)
    if isinstance(value, bool):
        return (3, 1.0 if value else 0.0)
    if isinstance(value, (int, float)):
        return (0, float(value))
    if isinstance(value, str):
        return (1, value.casefold() if ignore_case else value)
    return (2, str(value))


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "--numeric", action="store_true", help="compare field values as numbers"
    )
    parser.add_argument("fields", nargs="+", help="field names to sort by")
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    fields = utils.split_names(args.fields)
    columns = utils.columns_of(rows)
    if columns:
        for field in fields:
            if field not in columns:
                raise utils.DataError(f"no such field: {field}")
    out = list(rows)
    for field in reversed(fields):
        out.sort(
            key=lambda row, name=field: _sort_key(
                row.get(name), args.numeric, args.ignore_case
            ),
            reverse=args.reverse,
        )
    if args.schema:
        utils.emit_schema(out, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(out, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
