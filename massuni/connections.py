#!/usr/bin/env python3
"""connections — list network connections and listening sockets.

Replaces netstat and ss. Emits {protocol, local, remote, state} records
for TCP and UDP sockets. Example: connections | filter state == 'LISTEN'
"""

from __future__ import annotations

from . import utils

SCHEMA = [
    ("protocol", "string", "transport protocol (tcp, tcp4, udp, ...)"),
    ("local", "string", "local address and port"),
    ("remote", "string", "remote address and port"),
    ("state", "string", "socket state, empty for stateless protocols"),
]


def _parse_netstat(text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        protocol = parts[0]
        if not (protocol.startswith("tcp") or protocol.startswith("udp")):
            continue
        rows.append(
            {
                "protocol": protocol,
                "local": parts[3],
                "remote": parts[4],
                "state": parts[5] if len(parts) >= 6 else "",
            }
        )
    return rows


def _parse_ss(text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 6:
            continue
        protocol = parts[0]
        if not (protocol.startswith("tcp") or protocol.startswith("udp")):
            continue
        rows.append(
            {
                "protocol": protocol,
                "local": parts[4],
                "remote": parts[5],
                "state": parts[1],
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
    netstat = None
    try:
        netstat = utils.run_command(["netstat", "-an"])
    except utils.ToolError:
        netstat = None
    if netstat is not None and netstat.returncode == 0:
        rows = _parse_netstat(netstat.stdout)
    else:
        proc = utils.run_command(["ss", "-tuan"])
        if proc.returncode != 0:
            raise utils.ToolError(
                (netstat.stderr if netstat is not None else proc.stderr).strip()
                or "could not list connections"
            )
        rows = _parse_ss(proc.stdout)
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
