#!/usr/bin/env python3
"""mounts — list mounted filesystems as a table.

Replaces mount (and the mount listing of df). Emits {device,
mountpoint, fstype, options} records. Example: mounts | select mountpoint, fstype
"""

from __future__ import annotations

import re
from . import utils

SCHEMA = [
    ("device", "string", "device or boot source"),
    ("mountpoint", "path", "where the filesystem is mounted"),
    ("fstype", "string", "filesystem type"),
    ("options", "string", "comma-separated mount options"),
]

_LINUX = re.compile(
    r"^(?P<device>.+?) on (?P<mountpoint>.+?) type (?P<fstype>\S+) \((?P<options>.*)\)$"
)
_MAC = re.compile(r"^(?P<device>.+?) on (?P<mountpoint>.+?) \((?P<inside>.*)\)$")


def _parse(text: str) -> list[dict[str, str]]:
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        match = _LINUX.match(line)
        if match:
            rows.append(
                {
                    "device": match.group("device"),
                    "mountpoint": match.group("mountpoint"),
                    "fstype": match.group("fstype"),
                    "options": match.group("options"),
                }
            )
            continue
        match = _MAC.match(line)
        if not match:
            continue
        tokens = [t.strip() for t in match.group("inside").split(",") if t.strip()]
        if tokens and tokens[0].startswith("type "):
            fstype = tokens[0][5:].strip()
            options = ",".join(tokens[1:])
        elif tokens:
            fstype = tokens[0]
            options = ",".join(tokens[1:])
        else:
            fstype = ""
            options = ""
        rows.append(
            {
                "device": match.group("device"),
                "mountpoint": match.group("mountpoint"),
                "fstype": fstype,
                "options": options,
            }
        )
    return rows


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    proc = utils.run_command(["mount"])
    if proc.returncode != 0:
        raise utils.ToolError(proc.stderr.strip() or "mount failed")
    rows = _parse(proc.stdout)
    rows = utils.maybe_reverse(rows, args.reverse)  # type: ignore[arg-type]
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
