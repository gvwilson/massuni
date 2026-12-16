#!/usr/bin/env python3
"""connect — open an SSH session to a host.

Replaces ssh. Builds the system ssh command line (--user, --port,
--identity) and replaces this process with it, so the session and exit
status are ssh's own. Arguments after the host become the remote command.
Example: connect example.com --user alice
"""

from __future__ import annotations

import argparse
import os
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("--user", help="remote user name")
    parser.add_argument("--port", type=int, help="remote port")
    parser.add_argument("--identity", metavar="FILE", help="private key file")
    parser.add_argument("target", help="host name or user@host")
    parser.add_argument(
        "command", nargs=argparse.REMAINDER, help="optional remote command"
    )
    args = parser.parse_args()
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    argv = ["ssh"]
    if args.user:
        argv += ["-l", args.user]
    if args.port is not None:
        argv += ["-p", str(args.port)]
    if args.identity:
        argv += ["-i", args.identity]
    argv.append(args.target)
    argv.extend(command)
    try:
        os.execvp("ssh", argv)
    except FileNotFoundError as exc:
        raise utils.ToolError("required command not found: ssh") from exc
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
