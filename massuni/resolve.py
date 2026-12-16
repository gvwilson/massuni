#!/usr/bin/env python3
"""resolve — resolve a path to its canonical form and symlink target.

Replaces realpath and readlink. Emits one record with the given path,
its fully resolved canonical path, and the immediate symlink target (or
null when the path is not a symlink). Example: resolve ./link
"""

from __future__ import annotations

import os
from . import utils

SCHEMA = [
    ("path", "path", "the input path as given"),
    ("canonical", "path", "fully resolved absolute path"),
    ("target", "string", "immediate symlink target, or null if not a symlink"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("path", nargs="?", help="path to resolve")
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if args.path is None:
        raise utils.DataError("missing path")
    path = args.path
    if not os.path.lexists(path):
        raise utils.ToolError(f"no such path: {path}")
    canonical = os.path.realpath(path)
    target = os.readlink(path) if os.path.islink(path) else None
    rows = [{"path": path, "canonical": canonical, "target": target}]
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
