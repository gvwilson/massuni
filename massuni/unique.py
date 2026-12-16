#!/usr/bin/env python3
"""unique — drop duplicate rows from a typed table.

Reads a table on stdin and keeps the first row of each distinct value.
With field names, duplicates are judged on those fields only; without
them, on the whole row. Example: list . | select name | unique
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "fields", nargs="*", help="fields that define a duplicate (default: all)"
    )
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    fields = utils.split_names(args.fields)
    columns = utils.columns_of(rows)
    if fields and columns:
        for field in fields:
            if field not in columns:
                raise utils.DataError(f"no such field: {field}")
    seen: set[object] = set()
    out = []
    for row in rows:
        if fields:
            key = tuple(
                utils.freeze_value(row.get(field), args.ignore_case) for field in fields
            )
        else:
            key = tuple(
                (name, utils.freeze_value(row.get(name), args.ignore_case))
                for name in sorted(row)
            )
        if key not in seen:
            seen.add(key)
            out.append(row)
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
