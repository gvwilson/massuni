#!/usr/bin/env python3
"""system — report basic information about the current machine.

Replaces uname and hostname. Emits one record with {os, kernel,
hostname, arch, uptime}, where uptime is in seconds. Example:
system | to-table
"""

from __future__ import annotations

import os
import platform
import re
import socket
import time
from . import utils

SCHEMA = [
    ("os", "string", "operating system name"),
    ("kernel", "string", "kernel release string"),
    ("hostname", "string", "host name"),
    ("arch", "string", "machine architecture"),
    ("uptime", "integer", "uptime in seconds"),
]


def _uptime() -> int | None:
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as handle:
            return int(float(handle.read().split()[0]))
    except OSError, ValueError, IndexError:
        pass
    if platform.system() == "Darwin":
        try:
            proc = utils.run_command(["sysctl", "-n", "kern.boottime"])
            if proc.returncode == 0:
                match = re.search(r"sec\s*=\s*(\d+)", proc.stdout)
                if match:
                    return max(0, int(time.time()) - int(match.group(1)))
        except utils.ToolError:
            pass
    return None


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    row = {
        "os": platform.system(),
        "kernel": platform.release(),
        "hostname": socket.gethostname(),
        "arch": platform.machine(),
        "uptime": _uptime(),
    }
    utils.emit([row], quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
