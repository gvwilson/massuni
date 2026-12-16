#!/usr/bin/env python3
"""go — resolve a directory path for changing the shell's location.

Replaces cd. A child process cannot change its parent shell's working
directory, so go emits the target directory's absolute path as a scalar;
use it from the shell as: cd "$(go some/dir)". With no argument it
resolves the home directory.
"""

from __future__ import annotations

import os
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.scalar_schema("string", "directory path"))
    parser.add_argument("path", nargs="?", default="~", help="directory to resolve")
    args = parser.parse_args()
    path = os.path.expanduser(args.path)
    if not os.path.lexists(path):
        raise utils.ToolError(f"no such directory: {path}")
    if not os.path.isdir(path):
        raise utils.ToolError(f"not a directory: {path}")
    utils.emit(os.path.realpath(path), quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
