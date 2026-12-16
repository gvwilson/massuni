#!/usr/bin/env python3
"""link — create a hard or symbolic link to a path.

Replaces ln. Creates a hard link by default; --symbolic creates a
symbolic link. Existing link names are replaced only with --force, or
after confirmation with --interactive. Emits a table of created links.
Example: link target.txt alias.txt
"""

from __future__ import annotations

import os
from . import utils

SCHEMA = [
    ("path", "path", "link path"),
    ("target", "path", "path the link points to"),
    ("type", "string", "hard or symbolic"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument(
        "--symbolic", action="store_true", help="create a symbolic link"
    )
    parser.add_argument("target", help="path the link should point to")
    parser.add_argument(
        "linkname", nargs="?", help="name of the link (default: target basename)"
    )
    args = parser.parse_args()
    linkname = args.linkname or os.path.basename(args.target.rstrip("/"))
    if os.path.lexists(linkname):
        if args.interactive:
            if not utils.confirm(f"overwrite {linkname}?"):
                return utils.EXIT_SUCCESS
        elif not args.force:
            raise utils.ToolError(f"destination exists: {linkname} (use --force)")
        if os.path.isdir(linkname) and not os.path.islink(linkname):
            raise utils.ToolError(f"cannot overwrite directory: {linkname}")
        os.remove(linkname)
    if args.symbolic:
        os.symlink(args.target, linkname)
        kind = "symbolic"
    else:
        os.link(args.target, linkname)
        kind = "hard"
    rows = [{"path": linkname, "target": args.target, "type": kind}]
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
