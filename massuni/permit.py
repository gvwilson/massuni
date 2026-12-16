#!/usr/bin/env python3
"""permit — change mode, owner, or group of files and directories.

Replaces chmod, chown, and chgrp. Give --mode as octal digits (for
example 644), and/or --owner and --group as names or numeric ids. With
--recursive the change applies to the whole directory tree. Emits a
table of the resulting path permissions. Example: permit script --mode 755
"""

from __future__ import annotations

import grp
import os
import pwd
import stat
from . import utils

SCHEMA = [
    ("path", "path", "changed path"),
    ("mode", "string", "permission bits"),
    ("owner", "string", "owning user"),
    ("group", "string", "owning group"),
]


def _parse_mode(text: str) -> int:
    cleaned = text.strip().lower()
    if cleaned.startswith("0o"):
        cleaned = cleaned[2:]
    try:
        return int(cleaned, 8)
    except ValueError as exc:
        raise utils.DataError(
            f"invalid mode: {text} (use octal digits like 644)"
        ) from exc


def _resolve_user(name: str) -> int:
    try:
        return pwd.getpwnam(name).pw_uid
    except KeyError:
        if name.isdigit():
            return int(name)
        raise utils.ToolError(f"unknown user: {name}")


def _resolve_group(name: str) -> int:
    try:
        return grp.getgrnam(name).gr_gid
    except KeyError:
        if name.isdigit():
            return int(name)
        raise utils.ToolError(f"unknown group: {name}")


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


def _expand(paths: list[str], recursive: bool) -> list[str]:
    targets: list[str] = []
    for path in paths:
        if recursive and os.path.isdir(path) and not os.path.islink(path):
            targets.append(path)
            for root, dirs, files in os.walk(path):
                dirs.sort()
                files.sort()
                for name in dirs:
                    targets.append(os.path.join(root, name))
                for name in files:
                    targets.append(os.path.join(root, name))
        else:
            targets.append(path)
    return targets


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument("--mode", help="permission bits in octal, e.g. 644")
    parser.add_argument("--owner", help="owning user name or uid")
    parser.add_argument("--group", help="owning group name or gid")
    parser.add_argument("paths", nargs="+", help="paths to change")
    args = parser.parse_args()
    if args.mode is None and args.owner is None and args.group is None:
        raise utils.DataError("permit needs at least one of --mode, --owner, --group")
    mode = _parse_mode(args.mode) if args.mode is not None else None
    uid = _resolve_user(args.owner) if args.owner is not None else None
    gid = _resolve_group(args.group) if args.group is not None else None
    rows = []
    for path in _expand(list(args.paths), args.recursive):
        if not os.path.lexists(path):
            raise utils.ToolError(f"no such path: {path}")
        if mode is not None:
            os.chmod(path, mode)
        if uid is not None or gid is not None:
            os.chown(
                path, uid if uid is not None else -1, gid if gid is not None else -1
            )
        st = os.lstat(path)
        rows.append(
            {
                "path": path,
                "mode": stat.filemode(st.st_mode),
                "owner": _user_name(st.st_uid),
                "group": _group_name(st.st_gid),
            }
        )
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
