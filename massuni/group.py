#!/usr/bin/env python3
"""group — group rows of a typed table by a field.

Reads a table on stdin and emits one record per distinct value of the
named field, with the value, its count, and the list of grouped rows.
Example: list . | group type | select type, count
"""

from __future__ import annotations

from typing import Any

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("field", help="field to group rows by")
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    if rows and args.field not in utils.columns_of(rows):
        raise utils.DataError(f"no such field: {args.field}")
    groups: list[dict[str, Any]] = []
    index: dict[object, dict[str, Any]] = {}
    for row in rows:
        value = row.get(args.field)
        key = utils.freeze_value(value, args.ignore_case)
        if key not in index:
            group_row: dict[str, Any] = {
                args.field: value,
                "count": 0,
                "rows": [],
            }
            index[key] = group_row
            groups.append(group_row)
        group_row = index[key]
        group_row["count"] = int(group_row["count"]) + 1
        rows_list = group_row["rows"]
        assert isinstance(rows_list, list)
        rows_list.append(row)
    groups = utils.maybe_reverse(groups, args.reverse)
    if args.schema:
        utils.emit_schema(groups, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(groups, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
