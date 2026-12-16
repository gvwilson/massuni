#!/usr/bin/env python3
"""map — compute a new field for each row of a typed table.

Reads a table on stdin and adds or replaces one field per row, computed
with the shared expression language. Usage: map name = expression, or
map expression --as name. Example: seq 5 | map square = value * value
"""

from __future__ import annotations

import re
from . import utils

_ASSIGNMENT = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)\s*(.+)$", re.DOTALL)


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "--as",
        dest="as_field",
        metavar="NAME",
        help="name of the computed field when the expression has no assignment",
    )
    parser.add_argument(
        "expression",
        nargs="+",
        help="new_field = expression, or an expression with --as",
    )
    args = parser.parse_args()
    rows = utils.as_rows(utils.read_stdin())
    text = " ".join(args.expression)
    match = _ASSIGNMENT.match(text)
    if match:
        field = match.group(1)
        expression = match.group(2)
    elif args.as_field:
        field = args.as_field
        expression = text
    else:
        raise utils.DataError("map needs 'field = expression' or --as NAME")
    out = []
    for row in rows:
        value = utils.eval_expr(expression, row, ignore_case=args.ignore_case)
        result = dict(row)
        result[field] = value
        out.append(result)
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
