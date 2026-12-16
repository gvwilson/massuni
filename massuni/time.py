#!/usr/bin/env python3
"""time — report the current time in local, UTC, and epoch forms.

Replaces date. Emits one record with {now, utc, epoch}: now and utc are
ISO 8601 timestamps and epoch is seconds since 1970-01-01 UTC. Example:
time | select epoch | to-plain
"""

from __future__ import annotations

import datetime
import time
from . import utils

SCHEMA = [
    ("now", "timestamp", "current local time in ISO 8601 form"),
    ("utc", "timestamp", "current UTC time in ISO 8601 form"),
    ("epoch", "integer", "seconds since the Unix epoch"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    local = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    utc = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    row = {"now": local, "utc": utc, "epoch": int(time.time())}
    utils.emit([row], quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
