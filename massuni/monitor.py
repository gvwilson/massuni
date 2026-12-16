#!/usr/bin/env python3
"""monitor — snapshot running processes ordered by CPU use.

Replaces top with a single typed snapshot. Emits the same fields as
processes ({pid, ppid, user, cpu, mem, command}) sorted by cpu from
highest to lowest. Example: monitor | head 10
"""

from __future__ import annotations

from . import utils

SCHEMA = [
    ("pid", "integer", "process id"),
    ("ppid", "integer", "parent process id"),
    ("user", "string", "owning user"),
    ("cpu", "number", "cpu usage percentage"),
    ("mem", "number", "memory usage percentage"),
    ("command", "string", "command line with arguments"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    rows = utils.process_rows()
    rows.sort(
        key=lambda row: (
            -float(row.get("cpu") or 0),
            int(row.get("pid") or 0),
        )
    )
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
