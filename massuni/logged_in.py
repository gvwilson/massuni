#!/usr/bin/env python3
"""logged-in — list currently logged-in users and sessions.

Replaces who, w, and last. Emits {user, tty, host, since} records, with
since as an ISO 8601 timestamp. Example: logged-in | select user, tty
"""

from __future__ import annotations

import datetime
import re
from . import utils

SCHEMA = [
    ("user", "string", "login name"),
    ("tty", "string", "terminal or session name"),
    ("host", "string", "remote host, or null for a local session"),
    ("since", "timestamp", "session start time"),
]


def _parse_since(text: str) -> str:
    text = " ".join(text.split())
    now = datetime.datetime.now().astimezone()
    formats = [
        ("%Y %b %d %H:%M", True),
        ("%Y %b %d %H:%M:%S", True),
        ("%b %d %Y %H:%M", False),
        ("%Y-%m-%d %H:%M", False),
        ("%Y-%m-%d %H:%M:%S", False),
    ]
    for fmt, prepend_year in formats:
        candidate = f"{now.year} {text}" if prepend_year else text
        try:
            moment = datetime.datetime.strptime(candidate, fmt)
        except ValueError:
            continue
        if prepend_year or "%Y" not in fmt:
            moment = moment.replace(tzinfo=now.tzinfo)
            if moment > now + datetime.timedelta(days=1):
                try:
                    moment = moment.replace(year=now.year - 1)
                except ValueError:
                    continue
        else:
            moment = moment.replace(tzinfo=now.tzinfo)
        return moment.isoformat(timespec="seconds")
    return text


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    proc = utils.run_command(["who"])
    if proc.returncode != 0:
        raise utils.ToolError(proc.stderr.strip() or "who failed")
    rows = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        host = None
        host_match = re.search(r"\(([^)]*)\)\s*$", line)
        if host_match:
            host = host_match.group(1)
            line = line[: host_match.start()].rstrip()
        parts = line.split()
        if len(parts) < 4:
            continue
        since = _parse_since(" ".join(parts[2:]))
        rows.append(
            {
                "user": parts[0],
                "tty": parts[1],
                "host": host,
                "since": since,
            }
        )
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
