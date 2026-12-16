#!/usr/bin/env python3
"""tail — take the last N rows of a typed table.

Reads a table on stdin and emits its last N rows (default 10).
Example: list . | sort modified | tail 5
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "count", nargs="?", type=int, default=10, help="number of rows (default 10)"
    )
    args = parser.parse_args()
    if args.count < 0:
        raise utils.DataError("count must not be negative")
    rows = utils.as_rows(utils.read_stdin())
    out = rows[-args.count :] if args.count else []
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
