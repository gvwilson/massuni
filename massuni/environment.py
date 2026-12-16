#!/usr/bin/env python3
"""environment — list environment variables as a table.

Replaces env, printenv, and set. Emits {name, value} records sorted by
variable name. Example: environment | filter name == 'HOME'
"""

from __future__ import annotations

import os
from . import utils

SCHEMA = [
    ("name", "string", "environment variable name"),
    ("value", "string", "environment variable value"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    rows = [{"name": name, "value": os.environ[name]} for name in sorted(os.environ)]
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
