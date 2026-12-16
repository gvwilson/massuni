#!/usr/bin/env python3
"""filter — keep rows of a typed table matching a predicate.

Reads a table on stdin and keeps rows for which the predicate is true.
The predicate is a tiny expression over field names, with comparisons,
arithmetic, and and/or/not. Example: list . | filter size > 1000
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "predicate", nargs="+", help="expression to test, e.g. score > 100"
    )
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    expression = " ".join(args.predicate)
    out = [
        row
        for row in rows
        if utils.truthy(utils.eval_expr(expression, row, ignore_case=args.ignore_case))
    ]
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
