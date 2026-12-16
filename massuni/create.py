#!/usr/bin/env python3
"""create — create empty files, directories, or temporary paths.

Replaces touch, mkdir, and mktemp. By default creates empty files (or
leaves existing ones alone); --directory creates a directory tree, and
--temporary makes a new temporary file (or directory with --directory).
Emits a table of created paths with their type.
Example: create --directory build/cache
"""

from __future__ import annotations

import os
import tempfile
from . import utils

SCHEMA = [
    ("path", "path", "created path"),
    ("type", "string", "file or directory"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument(
        "--directory", action="store_true", help="create directories instead of files"
    )
    parser.add_argument(
        "--temporary",
        action="store_true",
        help="create a new temporary file or directory",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="paths to create (for --temporary: optional parent dir)",
    )
    args = parser.parse_args()
    rows = []
    if args.temporary:
        parent = args.paths[0] if args.paths else None
        if parent is not None and not os.path.isdir(parent):
            raise utils.DataError(f"not a directory: {parent}")
        if args.directory:
            path = tempfile.mkdtemp(prefix="massuni-", dir=parent)
            kind = "directory"
        else:
            handle, path = tempfile.mkstemp(prefix="massuni-", dir=parent)
            os.close(handle)
            kind = "file"
        rows.append({"path": path, "type": kind})
    else:
        if not args.paths:
            raise utils.DataError("no paths given")
        for path in args.paths:
            if args.directory:
                os.makedirs(path, exist_ok=True)
                kind = "directory"
            else:
                parent = os.path.dirname(os.path.abspath(path))
                if not os.path.isdir(parent):
                    raise utils.ToolError(f"no such directory: {parent}")
                with open(path, "a", encoding="utf-8"):
                    pass
                kind = "file"
            rows.append({"path": path, "type": kind})
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
