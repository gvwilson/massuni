#!/usr/bin/env python3
"""copy — copy files or directories to a destination.

Replaces cp. Copies sources to the destination; directories need
--recursive. Existing files are overwritten only with --force, or after
confirmation with --interactive. Emits a table of copied paths.
Example: copy notes.txt notes.bak
"""

from __future__ import annotations

import os
import shutil
from typing import Any
from . import utils

SCHEMA = [
    ("path", "path", "copied path"),
]


def _check_overwrite(target: str, args: Any) -> bool:
    if not os.path.lexists(target):
        return True
    if args.interactive:
        if not utils.confirm(f"overwrite {target}?"):
            return False
        return True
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
        raise utils.DataError("usage: copy SOURCE... DESTINATION")
    sources = paths[:-1]
    destination = paths[-1]
    dest_is_dir = os.path.isdir(destination)
    if len(sources) > 1 and not dest_is_dir:
        raise utils.DataError(
            "destination must be an existing directory when copying several sources"
        )
    copied = []
    for source in sources:
        if not os.path.lexists(source):
            raise utils.ToolError(f"no such path: {source}")
        is_dir = os.path.isdir(source) and not os.path.islink(source)
        if is_dir and not args.recursive:
            raise utils.ToolError(f"{source} is a directory (use --recursive)")
        if dest_is_dir:
            target = os.path.join(destination, os.path.basename(source.rstrip("/")))
        else:
            target = destination
        if not _check_overwrite(target, args):
            continue
        occupied = os.path.lexists(target)
        if is_dir:
            if occupied:
                if os.path.isdir(target) and not os.path.islink(target):
                    shutil.copytree(source, target, dirs_exist_ok=True)
                else:
                    os.remove(target)
                    shutil.copytree(source, target)
            else:
                shutil.copytree(source, target)
        else:
            if occupied and os.path.isdir(target) and not os.path.islink(target):
                shutil.rmtree(target)
            shutil.copy2(source, target)
        copied.append({"path": target})
    copied = utils.maybe_reverse(copied, args.reverse)
    utils.emit(copied, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
