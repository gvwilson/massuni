#!/usr/bin/env python3
"""move — move or rename files and directories.

Replaces mv. Moves sources to the destination; existing targets are
overwritten only with --force, or after confirmation with --interactive.
Emits a table of destination paths. Example: move draft.txt notes/final.txt
"""

from __future__ import annotations

import os
import shutil
from typing import Any
from . import utils

SCHEMA = [
    ("path", "path", "destination path"),
]


def _check_overwrite(target: str, args: Any) -> bool:
    if not os.path.lexists(target):
        return True
    if args.interactive:
        return utils.confirm(f"overwrite {target}?")
    if args.force:
        return True
    raise utils.ToolError(f"destination exists: {target} (use --force)")


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument("paths", nargs="+", help="SOURCE... DESTINATION")
    args = parser.parse_args()
    paths = args.paths
    if len(paths) < 2:
        raise utils.DataError("usage: move SOURCE... DESTINATION")
    sources = paths[:-1]
    destination = paths[-1]
    dest_is_dir = os.path.isdir(destination)
    if len(sources) > 1 and not dest_is_dir:
        raise utils.DataError(
            "destination must be an existing directory when moving several sources"
        )
    moved = []
    for source in sources:
        if not os.path.lexists(source):
            raise utils.ToolError(f"no such path: {source}")
        if dest_is_dir:
            target = os.path.join(destination, os.path.basename(source.rstrip("/")))
        else:
            target = destination
        if not _check_overwrite(target, args):
            continue
        if os.path.lexists(target):
            if os.path.isdir(target) and not os.path.islink(target):
                shutil.rmtree(target)
            else:
                os.remove(target)
        shutil.move(source, target)
        moved.append({"path": target})
    moved = utils.maybe_reverse(moved, args.reverse)
    utils.emit(moved, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
