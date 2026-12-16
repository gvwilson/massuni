#!/usr/bin/env python3
"""which — locate executables on the PATH.

Replaces which, whereis, and type. Emits one {name, path} record per
name, with path null when the executable is not found; exits 1 if any
name is missing. Example: which python3 git
"""

from __future__ import annotations

import shutil
from . import utils

SCHEMA = [
    ("name", "string", "executable name"),
    ("path", "path", "location on PATH, or null"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument("names", nargs="+", help="executable names to locate")
    args = parser.parse_args()
    rows = []
    missing = False
    for name in args.names:
        path = shutil.which(name)
        if path is None:
            missing = True
        rows.append({"name": name, "path": path})
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_FAILURE if missing else utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
