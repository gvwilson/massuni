#!/usr/bin/env python3
"""join — relational join of a stdin table with another table.

Reads the left table on stdin and joins it with the right table file
(wire format, JSON, or CSV) on equal values of --on field. Conflicting
right-hand field names get a _right suffix. Example:
read left.json --string | from-json | join right.csv --on id
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "--on", required=True, help="field to join on (comma-separated for several)"
    )
    parser.add_argument("right", help="right-hand table file")
    args = parser.parse_args()
    if args.right == "-":
        raise utils.DataError("both join tables cannot come from stdin")
    left = utils.as_rows(utils.read_stdin())
    right = utils.as_rows(utils.load_data_file(args.right))
    on_fields = utils.split_names([args.on])
    if not on_fields:
        raise utils.DataError("--on needs a field name")
    left_columns = utils.columns_of(left)
    right_columns = utils.columns_of(right)
    for field in on_fields:
        if left and field not in left_columns:
            raise utils.DataError(f"no such field in left table: {field}")
        if right and field not in right_columns:
            raise utils.DataError(f"no such field in right table: {field}")
    rename: dict[str, str] = {}
    used = set(left_columns)
    for column in right_columns:
        if column in on_fields:
            continue
        target = column
        if target in used:
            target = f"{column}_right"
            suffix = 2
            while target in used:
                target = f"{column}_right{suffix}"
                suffix += 1
        rename[column] = target
        used.add(target)
    if not left_columns or not right_columns:
        if args.schema:
            utils.emit_schema([], quiet=args.quiet, human=args.human)
            return utils.EXIT_SUCCESS
        utils.emit([], quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    index: dict[object, list[dict[str, object]]] = {}
    for row in right:
        key = tuple(
            utils.freeze_value(row.get(field), args.ignore_case) for field in on_fields
        )
        index.setdefault(key, []).append(row)
    out = []
    for left_row in left:
        key = tuple(
            utils.freeze_value(left_row.get(field), args.ignore_case)
            for field in on_fields
        )
        for right_row in index.get(key, []):
            merged = dict(left_row)
            for column, target in rename.items():
                merged[target] = right_row.get(column)
            out.append(merged)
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
