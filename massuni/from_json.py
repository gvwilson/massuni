#!/usr/bin/env python3
"""from-json — parse JSON text into typed data.

Reads JSON from stdin (or from a path argument), unwrapping a typed scalar
string or line records when needed, and emits the result as typed data.
A JSON array of objects becomes a table; anything else is a scalar.
Example: read data.json --string | from-json | flatten
"""

from __future__ import annotations

import json
import sys
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("path", nargs="?", help="file to read (default: stdin)")
    args = parser.parse_args()
    text = utils.unwrap_text(utils.read_text_input(args.path))
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise utils.DataError(f"invalid JSON: {exc}") from exc
    if isinstance(value, list) and all(isinstance(row, dict) for row in value):
        data = value
    else:
        data = value
    if args.schema:
        utils.emit_schema(data, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(data, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
