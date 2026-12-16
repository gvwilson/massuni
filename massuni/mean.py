#!/usr/bin/env python3
"""mean — average the numeric values of a field.

Reads a table on stdin and emits the mean of the named field as a
scalar (null for an empty table). Example: processes | mean cpu
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("field", help="numeric field to average")
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    values = utils.numeric_values(rows, args.field)
    result = (sum(values) / len(values)) if values else None
    if args.schema:
        utils.emit_schema(result, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(result, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
