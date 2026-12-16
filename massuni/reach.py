#!/usr/bin/env python3
"""reach — test whether a host responds to ping.

Replaces ping by running the system ping for --count probes. Emits one
{host, reachable, latency} record, where latency is the lowest reply
time in milliseconds (or null). Exits 0 when reachable and 1 otherwise.
Example: reach example.com --count 3
"""

from __future__ import annotations

import re
from . import utils

SCHEMA = [
    ("host", "string", "host name or address"),
    ("reachable", "boolean", "whether the host responded"),
    ("latency", "number", "lowest reply time in ms, or null"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument(
        "--count", type=int, default=1, help="number of probes (default 1)"
    )
    parser.add_argument("host", help="host name or address to ping")
    args = parser.parse_args()
    if args.count < 1:
        raise utils.DataError("--count must be at least 1")
    proc = utils.run_command(["ping", "-c", str(args.count), args.host])
    times = [
        float(match) for match in re.findall(r"time[=<]([\d.]+)\s*ms", proc.stdout)
    ]
    reachable = proc.returncode == 0 and bool(times)
    row = {
        "host": args.host,
        "reachable": reachable,
        "latency": min(times) if times else None,
    }
    utils.emit([row], quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS if reachable else utils.EXIT_FAILURE


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
