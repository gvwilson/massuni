#!/usr/bin/env python3
"""send — copy files to or from a remote host.

Replaces scp, sftp, and rsync by driving the system scp program.
Directories need --recursive; --port and --identity configure the
connection, and --user supplies the remote user for host:path
destinations. Example: send report.pdf alice@example.com:reports/
"""

from __future__ import annotations

import subprocess
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("--user", help="remote user name")
    parser.add_argument("--port", type=int, help="remote port")
    parser.add_argument("--identity", metavar="FILE", help="private key file")
    parser.add_argument("paths", nargs="+", help="SOURCE... DESTINATION")
    args = parser.parse_args()
    if len(args.paths) < 2:
        raise utils.DataError("usage: send SOURCE... DESTINATION")
    sources = list(args.paths[:-1])
    destination = args.paths[-1]
    if args.user and ":" in destination and "@" not in destination.split(":", 1)[0]:
        destination = f"{args.user}@{destination}"
    argv = ["scp"]
    if args.recursive:
        argv.append("-r")
    if args.port is not None:
        argv += ["-P", str(args.port)]
    if args.identity:
        argv += ["-i", args.identity]
    argv += sources + [destination]
    try:
        proc = subprocess.run(argv)
    except FileNotFoundError as exc:
        raise utils.ToolError("required command not found: scp") from exc
    return proc.returncode


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
