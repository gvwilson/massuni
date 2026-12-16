#!/usr/bin/env python3
"""interfaces — list network interfaces and their addresses.

Replaces ifconfig and `ip addr`. Emits {name, address, mac, state}, one
record per address of each interface. Example: interfaces | select name, address, state
"""

from __future__ import annotations

import re
from typing import Any
from . import utils

SCHEMA = [
    ("name", "string", "interface name"),
    ("address", "string", "IP address assigned to the interface"),
    ("mac", "string", "link-layer hardware address"),
    ("state", "string", "interface state (up, down, inactive, ...)"),
]


def _parse_ifconfig(text: str) -> list[dict[str, Any]]:
    interfaces: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if not raw[0].isspace():
            if current is not None:
                interfaces.append(current)
            name = raw.split(":", 1)[0].strip()
            flags_match = re.search(r"<([^>]*)>", raw)
            flags = set(flags_match.group(1).split(",")) if flags_match else set()
            state = "up" if "UP" in flags else "down"
            current = {"name": name, "mac": None, "state": state, "addresses": []}
        elif current is not None:
            line = raw.strip()
            if line.startswith("ether ") or line.startswith("lladdr "):
                parts = line.split()
                if len(parts) >= 2:
                    current["mac"] = parts[1]
            elif line.startswith("inet ") or line.startswith("inet6 "):
                parts = line.split()
                if len(parts) >= 2:
                    current["addresses"].append(parts[1])
            elif line.startswith("status:"):
                status = line.split(":", 1)[1].strip().lower()
                if status and status != "active":
                    current["state"] = status
    if current is not None:
        interfaces.append(current)
    return interfaces


def _parse_ip(text: str) -> list[dict[str, Any]]:
    by_name: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for line in text.splitlines():
        match = re.match(r"\d+:\s+([^:@\s]+)", line)
        if not match:
            continue
        name = match.group(1)
        if name not in by_name:
            by_name[name] = {
                "name": name,
                "mac": None,
                "state": "up" if "UP" in line else "down",
                "addresses": [],
            }
            order.append(name)
        for addr in re.finditer(r"\binet6?\s+([0-9a-fA-F:.]+)/\d+", line):
            by_name[name]["addresses"].append(addr.group(1))
        mac = re.search(r"link/ether\s+([0-9a-fA-F:]+)", line)
        if mac:
            by_name[name]["mac"] = mac.group(1)
    return [by_name[name] for name in order]


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    parsed: list[dict[str, Any]] = []
    try:
        proc = utils.run_command(["ifconfig", "-a"])
        if proc.returncode == 0 and proc.stdout.strip():
            parsed = _parse_ifconfig(proc.stdout)
    except utils.ToolError:
        parsed = []
    if not parsed:
        proc = utils.run_command(["ip", "-o", "addr", "show"])
        if proc.returncode != 0:
            raise utils.ToolError(proc.stderr.strip() or "could not list interfaces")
        parsed = _parse_ip(proc.stdout)
    rows = []
    for interface in parsed:
        addresses = interface["addresses"] or [None]
        for address in addresses:
            rows.append(
                {
                    "name": interface["name"],
                    "address": address,
                    "mac": interface["mac"],
                    "state": interface["state"],
                }
            )
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
