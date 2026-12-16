#!/usr/bin/env python3
"""remove — remove files and directories.

Replaces rm and rmdir. Non-empty directories require --recursive;
--force ignores missing paths, and --interactive asks before each
removal. Emits a table of removed paths. Example: remove old.log --force
"""

from __future__ import annotations

import os
import shutil
from . import utils

SCHEMA = [
    ("path", "path", "removed path"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument("paths", nargs="+", help="paths to remove")
    args = parser.parse_args()
    removed = []
    for path in args.paths:
        if not os.path.lexists(path):
            if args.force:
                continue
            raise utils.ToolError(f"no such path: {path}")
        if args.interactive and not utils.confirm(f"remove {path}?"):
            continue
        if os.path.isdir(path) and not os.path.islink(path):
            if args.recursive:
                shutil.rmtree(path)
            else:
                try:
                    os.rmdir(path)
                except OSError as exc:
                    raise utils.ToolError(
                        f"directory not empty: {path} (use --recursive)"
                    ) from exc
        else:
            os.remove(path)
        removed.append({"path": path})
    removed = utils.maybe_reverse(removed, args.reverse)
    utils.emit(removed, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
