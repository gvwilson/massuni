#!/usr/bin/env python3
"""user — report the current user's identity and groups.

Replaces whoami, id, and groups. Emits one record with {name, uid, gid,
groups}, where groups is the list of group names the user belongs to.
Example: user | to-json
"""

from __future__ import annotations

import grp
import os
import pwd
from . import utils

SCHEMA = [
    ("name", "string", "user login name"),
    ("uid", "integer", "numeric user id"),
    ("gid", "integer", "numeric primary group id"),
    ("groups", "list", "names of groups the user belongs to"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    pw = pwd.getpwuid(os.getuid())
    gid = pw.pw_gid
    group_ids = [gid] + [item for item in os.getgroups() if item != gid]
    names = []
    for group_id in group_ids:
        try:
            names.append(grp.getgrgid(group_id).gr_name)
        except KeyError:
            names.append(str(group_id))
    row = {"name": pw.pw_name, "uid": pw.pw_uid, "gid": gid, "groups": names}
    utils.emit([row], quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
