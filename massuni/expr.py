#!/usr/bin/env python3
"""expr — evaluate an expression and emit its value.

Evaluates the shared expression language (numbers, strings, comparison,
arithmetic, boolean and/or/not, parentheses) and emits the resulting
scalar. Example: expr '2 * 3 == 6'
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.scalar_schema("any", "expression result"))
    parser.add_argument("expression", nargs="+", help="expression to evaluate")
    args = parser.parse_args()
    value = utils.eval_expr(
        " ".join(args.expression), None, ignore_case=args.ignore_case
    )
    utils.emit(value, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
