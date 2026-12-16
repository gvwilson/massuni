#!/usr/bin/env python3
"""sum — total the numeric values of a field.

Reads a table on stdin and emits the sum of the named field as a scalar
(0 for an empty table). Example: list . | sum size
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("field", help="numeric field to add")
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    values = utils.numeric_values(rows, args.field)
    total = sum(values)
    if args.schema:
        utils.emit_schema(total, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(total, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
