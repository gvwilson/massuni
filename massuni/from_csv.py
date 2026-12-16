#!/usr/bin/env python3
"""from-csv — parse CSV text into a typed table.

Reads CSV from stdin (or from a path argument), using the first row as
field names, and emits one record per row. Values stay strings because
CSV carries no types. Example: read data.csv --string | from-csv
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("path", nargs="?", help="file to read (default: stdin)")
    args = parser.parse_args()
    text = utils.unwrap_text(utils.read_text_input(args.path))
    rows = utils.parse_csv_text(text)
    if args.schema:
        utils.emit_schema(rows, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
