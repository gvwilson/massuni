#!/usr/bin/env python3
"""flatten — unnest a nested field of a table.

Reads typed data on stdin. List-valued fields are unnestled into one row
per element (record elements merge their keys into the row); dict-valued
fields expand into dotted columns. With no field argument, every
list/dict field is flattened. Example: read data.json --string | from json | flatten
"""

from __future__ import annotations

from typing import Any
from . import utils


def _normalize(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list) and all(isinstance(row, dict) for row in data):
        return data
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [{"value": item} for item in data]
    raise utils.DataError("flatten expects a table, record, or list on input")


def _unnest(row: dict[str, Any], candidates: list[str]) -> list[dict[str, Any]]:
    for index, field in enumerate(candidates):
        if field not in row:
            continue
        value = row[field]
        rest = candidates[:index] + candidates[index + 1 :]
        if isinstance(value, list):
            out: list[dict[str, Any]] = []
            base = {key: item for key, item in row.items() if key != field}
            for element in value:
                if isinstance(element, dict):
                    merged = dict(base)
                    merged.update(element)
                else:
                    merged = dict(base)
                    merged[field] = element
                out.extend(_unnest(merged, rest))
            return out
        if isinstance(value, dict):
            merged = {key: item for key, item in row.items() if key != field}
            for key, item in value.items():
                merged[f"{field}.{key}"] = item
            return _unnest(merged, rest)
    return [row]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "field", nargs="?", help="field to unnest (default: all list/dict fields)"
    )
    args = parser.parse_args()
    rows = _normalize(utils.read_stdin())
    if args.field is not None:
        if rows and args.field not in utils.columns_of(rows):
            raise utils.DataError(f"no such field: {args.field}")
        candidates = [args.field]
    else:
        candidates = [
            col
            for col in utils.columns_of(rows)
            if any(isinstance(row.get(col), (list, dict)) for row in rows)
        ]
    out: list[dict[str, Any]] = []
    for row in rows:
        out.extend(_unnest(row, candidates))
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
