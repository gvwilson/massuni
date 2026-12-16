#!/usr/bin/env python3
"""schema — report the fields and types of typed data from stdin.

Reads typed data on stdin and emits its inferred schema as {field, type,
description} records. Works after any pipeline: list . | sort size | schema
"""

from __future__ import annotations

from . import utils

SCHEMA = [
    ("field", "string", "field name, or null for a scalar"),
    ("type", "string", "inferred field type"),
    ("description", "string", "field description"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    args = parser.parse_args()
    data = utils.read_stdin()
    utils.emit_schema(data, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
