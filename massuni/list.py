#!/usr/bin/env python3
"""list — list files and directories as a table of records.

Replaces ls and stat. Emits one record per entry with name, type, size,
modified, mode, owner, and group. Use --schema for the field list. The
--long flag is accepted for ls -l familiarity; all fields are always
included. Example: list . | sort size --numeric | tail 5
"""

from __future__ import annotations

import grp
import os
import pwd
import stat
from . import utils

SCHEMA = [
    ("name", "path", "file or directory name"),
    ("type", "string", "file, directory, or symlink"),
    ("size", "bytes", "size in bytes"),
    ("modified", "timestamp", "time of last modification"),
    ("mode", "string", "permission bits"),
    ("owner", "string", "owning user"),
    ("group", "string", "owning group"),
]


def _user_name(uid: int) -> str:
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)


def _group_name(gid: int) -> str:
    try:
        return grp.getgrgid(gid).gr_name
    except KeyError:
        return str(gid)


def _kind(mode: int) -> str:
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISDIR(mode):
        return "directory"
    return "file"


def _record(full_path: str, name: str) -> dict[str, object]:
    st = os.lstat(full_path)
    return {
        "name": name,
        "type": _kind(st.st_mode),
        "size": st.st_size,
        "modified": utils.iso_time(st.st_mtime),
        "mode": stat.filemode(st.st_mode),
        "owner": _user_name(st.st_uid),
        "group": _group_name(st.st_gid),
    }


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument(
        "--long",
        action="store_true",
        help="accepted for ls -l familiarity; all fields are always included",
    )
    utils.add_schema_flag(parser)
    parser.add_argument("path", nargs="?", default=".", help="path to list")
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    path = args.path
    rows: list[dict[str, object]] = []
    if os.path.isdir(path):
        with os.scandir(path) as entries:
            names = sorted(entry.name for entry in entries)
        for name in names:
            rows.append(_record(os.path.join(path, name), name))
    else:
        name = os.path.basename(path.rstrip("/")) or path
        rows.append(_record(path, name))
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
