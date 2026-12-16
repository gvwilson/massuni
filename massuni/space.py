#!/usr/bin/env python3
"""space — report filesystem sizes and free space.

Replaces df. Emits {filesystem, size, used, available, mount} with sizes
in bytes, one row per mounted filesystem (or for the paths given).
Example: space | filter available < 1073741824
"""

from __future__ import annotations

from . import utils

SCHEMA = [
    ("filesystem", "string", "filesystem device name"),
    ("size", "bytes", "total size in bytes"),
    ("used", "bytes", "space used in bytes"),
    ("available", "bytes", "space available in bytes"),
    ("mount", "path", "mount point"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("paths", nargs="*", help="filesystems or paths to report")
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    command = ["df", "-Pk"] + list(args.paths)
    proc = utils.run_command(command)
    if proc.returncode != 0:
        raise utils.ToolError(proc.stderr.strip() or "df failed")
    rows = []
    lines = proc.stdout.splitlines()
    for line in lines[1:]:
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        try:
            blocks = int(parts[1])
            used = int(parts[2])
            available = int(parts[3])
        except ValueError:
            continue
        rows.append(
            {
                "filesystem": parts[0],
                "size": blocks * 1024,
                "used": used * 1024,
                "available": available * 1024,
                "mount": parts[5].strip(),
            }
        )
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
