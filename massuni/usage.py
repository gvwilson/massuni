#!/usr/bin/env python3
"""usage — report total size and file count for paths.

Replaces du. For each path emits {path, size, files}, where size is the
recursive total in bytes and files counts non-directory entries. Use
--human for readable sizes when displayed. Example: usage --human
"""

from __future__ import annotations

import os
from . import utils

SCHEMA = [
    ("path", "path", "the path measured"),
    ("size", "bytes", "recursive total size in bytes"),
    ("files", "integer", "number of files below the path"),
]


def _measure(path: str) -> tuple[int, int]:
    if os.path.islink(path) or not os.path.isdir(path):
        st = os.lstat(path)
        return st.st_size, 1
    total = 0
    files = 0
    for root, _dirs, names in os.walk(path, followlinks=False):
        for name in names:
            full = os.path.join(root, name)
            try:
                st = os.lstat(full)
            except OSError:
                continue
            total += st.st_size
            files += 1
    return total, files


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "paths", nargs="*", help="paths to measure (default: current directory)"
    )
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    paths = list(args.paths) if args.paths else ["."]
    rows = []
    for path in paths:
        if not os.path.lexists(path):
            raise utils.ToolError(f"no such path: {path}")
        size, files = _measure(path)
        rows.append({"path": path, "size": size, "files": files})
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
