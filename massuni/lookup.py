#!/usr/bin/env python3
"""lookup — resolve a host name into DNS records.

Replaces dig, nslookup, and host. Without --type it emits A and AAAA
addresses using the standard library resolver; with --type (A, AAAA,
MX, TXT, CNAME, NS, PTR, ...) it queries that record type through the
system DNS tooling (dig or host). Emits {name, type, value} records.
Example: lookup example.com
"""

from __future__ import annotations

import shutil
import socket
from . import utils

SCHEMA = [
    ("name", "string", "host name or address"),
    ("type", "string", "record type"),
    ("value", "string", "record value"),
]


def _socket_addresses(
    name: str, families: list[tuple[int, str]]
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    errors: list[str] = []
    for family, label in families:
        try:
            infos = socket.getaddrinfo(name, None, family, socket.SOCK_STREAM)
        except socket.gaierror as exc:
            errors.append(str(exc))
            continue
        seen: set[str] = set()
        for info in infos:
            address = str(info[4][0])
            if address in seen:
                continue
            seen.add(address)
            rows.append({"name": name, "type": label, "value": address})
    if not rows and errors:
        raise utils.ToolError(errors[0])
    return rows


def _clean_txt(value: str) -> str:
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1].replace('" "', "")
    return value


def _via_dig(name: str, rtype: str) -> list[str]:
    proc = utils.run_command(["dig", "+short", rtype, name])
    if proc.returncode != 0:
        raise utils.ToolError(proc.stderr.strip() or "dig failed")
    values = []
    for line in proc.stdout.splitlines():
        text = line.strip()
        if text:
            values.append(_clean_txt(text) if rtype == "TXT" else text)
    return values


def _via_host(name: str, rtype: str) -> list[str]:
    proc = utils.run_command(["host", "-t", rtype, name])
    values = []
    markers = [
        ("handled by ", False),
        ("descriptive text ", True),
        (" is an alias for ", True),
        (" name server ", True),
        (" domain name pointer ", True),
        (" has IPv6 address ", False),
        (" has address ", False),
    ]
    for line in proc.stdout.splitlines():
        text = line.strip()
        for marker, trim_dot in markers:
            if marker in text:
                value = text.split(marker, 1)[1].strip()
                if trim_dot:
                    value = value.rstrip(".")
                if marker == "descriptive text ":
                    value = value.strip('"')
                values.append(value)
                break
    if proc.returncode != 0 and not values:
        raise utils.ToolError(proc.stderr.strip() or "host failed")
    return values


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument(
        "--type",
        dest="rtype",
        metavar="TYPE",
        help="record type such as A, AAAA, MX, TXT, CNAME, NS, PTR",
    )
    parser.add_argument("name", help="host name or address to look up")
    args = parser.parse_args()
    rtype = args.rtype.upper() if args.rtype else None
    if rtype is None:
        rows = _socket_addresses(
            args.name,
            [(socket.AF_INET, "A"), (socket.AF_INET6, "AAAA")],
        )
    elif rtype == "A":
        rows = _socket_addresses(args.name, [(socket.AF_INET, "A")])
    elif rtype == "AAAA":
        rows = _socket_addresses(args.name, [(socket.AF_INET6, "AAAA")])
    else:
        if shutil.which("dig"):
            values = _via_dig(args.name, rtype)
        elif shutil.which("host"):
            values = _via_host(args.name, rtype)
        else:
            raise utils.ToolError("no DNS query tool found (need dig or host)")
        rows = [{"name": args.name, "type": rtype, "value": value} for value in values]
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
