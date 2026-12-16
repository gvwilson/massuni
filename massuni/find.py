#!/usr/bin/env python3
"""find — find files and directories as a table of records.

Replaces find and locate. Walks a path recursively (without following
symlinks) and emits {path, type, size, modified}. --name filters by a
glob on the basename and --type filters file, directory, or symlink.
Example: find . --name '*.py'
"""

from __future__ import annotations

import fnmatch
import os
import stat
from typing import Any
from . import utils

SCHEMA = [
    ("path", "path", "path of the entry"),
    ("type", "string", "file, directory, or symlink"),
    ("size", "bytes", "size in bytes"),
    ("modified", "timestamp", "time of last modification"),
]


def _kind(mode: int) -> str:
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISDIR(mode):
        return "directory"
    return "file"


def _walk(path: str, args: Any, out: list[dict[str, Any]]) -> None:
    st = os.lstat(path)
    kind = _kind(st.st_mode)
    base = os.path.basename(path.rstrip("/")) or path
    matched = True
    if args.name:
        if args.ignore_case:
            matched = fnmatch.fnmatchcase(base.casefold(), args.name.casefold())
        else:
            matched = fnmatch.fnmatchcase(base, args.name)
    if matched and (not args.type or args.type == kind):
        out.append(
            {
                "path": path,
                "type": kind,
                "size": st.st_size,
                "modified": utils.iso_time(st.st_mtime),
            }
        )
    if kind == "directory":
        with os.scandir(path) as scanner:
            names = sorted(entry.name for entry in scanner)
        for name in names:
            _walk(os.path.join(path, name), args, out)


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("--name", help="glob pattern to match basenames against")
    parser.add_argument(
        "--type", choices=["file", "directory", "symlink"], help="entry type to keep"
    )
    utils.add_schema_flag(parser)
    parser.add_argument("path", nargs="?", default=".", help="root path to walk")
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    rows: list[dict[str, Any]] = []
    _walk(args.path, args, rows)
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
