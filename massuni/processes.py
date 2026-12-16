#!/usr/bin/env python3
"""processes — list running processes as a table of records.

Replaces ps. Emits {pid, ppid, user, cpu, mem, command} for every
process visible to the current user. Example: processes | sort cpu --numeric | head 10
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
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
