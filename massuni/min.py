#!/usr/bin/env python3
"""min — smallest numeric value of a field.

Reads a table on stdin and emits the minimum of the named field as a
scalar (null for an empty table). Example: list . | min size
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("field", help="numeric field to inspect")
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    values = utils.numeric_values(rows, args.field)
    utils.emit(min(values) if values else None, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
