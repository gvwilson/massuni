#!/usr/bin/env python3
"""select — keep named columns from a typed table.

Reads a table on stdin and emits only the named fields, in the order
given. Fields may be comma-separated. Example: list . | select name, size
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("fields", nargs="+", help="field names to keep")
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    fields = utils.split_names(args.fields)
    if not fields:
        raise utils.DataError("no fields given")
    columns = utils.columns_of(rows)
    if columns:
        for field in fields:
            if field not in columns:
                raise utils.DataError(f"no such field: {field}")
    out = [{field: row.get(field) for field in fields} for row in rows]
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
