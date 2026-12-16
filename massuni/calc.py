#!/usr/bin/env python3
"""calc — evaluate an arithmetic expression.

Replaces bc and calculator use. Evaluates numbers, + - * / // % **,
parentheses, and unary signs with the shared expression evaluator and
emits one numeric scalar. Example: calc '(2 + 3) * 4'
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.scalar_schema("number", "numeric result"))
    parser.add_argument("expression", nargs="+", help="arithmetic expression")
    args = parser.parse_args()
    value = utils.eval_expr(
        " ".join(args.expression), None, ignore_case=args.ignore_case
    )
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise utils.DataError("calc expression did not produce a number")
    utils.emit(value, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
