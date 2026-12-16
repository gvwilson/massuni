#!/usr/bin/env python3
"""trace — trace the network route to a host.

Replaces traceroute by running the system traceroute. Emits one record
per hop with {hop, host, address, times}, where times lists reply times
in milliseconds. Example: trace example.com
"""

from __future__ import annotations

import ipaddress
import re
from . import utils

SCHEMA = [
    ("hop", "integer", "hop number"),
    ("host", "string", "hop host name, or null"),
    ("address", "string", "hop IP address, or null"),
    ("times", "list", "reply times in milliseconds"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument("host", help="host to trace")
    args = parser.parse_args()
    proc = utils.run_command(["traceroute", "-m", "30", "-w", "1", args.host])
    if proc.returncode != 0 and not proc.stdout.strip():
        raise utils.ToolError(proc.stderr.strip() or "traceroute failed")
    rows = []
    for line in proc.stdout.splitlines():
        match = re.match(r"^\s*(\d+)\s+(.*)$", line)
        if not match:
            continue
        hop = int(match.group(1))
        rest = match.group(2)
        times = [float(value) for value in re.findall(r"([\d.]+)\s*ms", rest)]
        cleaned = re.sub(r"\s*([\d.]+)\s*ms", "", rest).strip()
        host: str | None = None
        address: str | None = None
        if cleaned and set(cleaned.replace(" ", "")) == {"*"}:
            pass
        else:
            paren = re.search(r"\(([^)]+)\)", cleaned)
            if paren:
                address = paren.group(1).strip()
                host = cleaned[: paren.start()].strip() or None
            elif cleaned:
                token = cleaned.split()[0]
                host = token
                try:
                    ipaddress.ip_address(token)
                    address = token
                except ValueError:
                    address = None
        rows.append({"hop": hop, "host": host, "address": address, "times": times})
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS if rows else utils.EXIT_FAILURE


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
