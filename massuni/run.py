#!/usr/bin/env python3
"""run — run a command with niceness, a timeout, or detached.

Replaces nice, timeout, and nohup. Options come before the command:
--nice N sets scheduling niceness, --timeout SECONDS stops the command
after that long (exit 124), and --detach starts it in its own session
and returns immediately. Example: run --timeout 5 sleep 10
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("--nice", type=int, help="scheduling niceness value")
    parser.add_argument(
        "--timeout",
        type=float,
        metavar="SECONDS",
        help="stop the command after this long",
    )
    parser.add_argument(
        "--detach", action="store_true", help="start detached and return immediately"
    )
    parser.add_argument("command", nargs=argparse.REMAINDER, help="command to run")
    args = parser.parse_args()
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        raise utils.DataError("missing command")
    if args.timeout is not None and args.timeout <= 0:
        raise utils.DataError("--timeout must be positive")
    if args.nice is not None and args.nice < 0:
        raise utils.DataError("--nice must not be negative")
    preexec = (lambda: os.nice(args.nice)) if args.nice is not None else None
    if args.detach:
        try:
            subprocess.Popen(
                command,
                start_new_session=True,
                preexec_fn=preexec,
            )
        except FileNotFoundError as exc:
            raise utils.ToolError(f"command not found: {command[0]}") from exc
        return utils.EXIT_SUCCESS
    try:
        if args.timeout is not None:
            proc = subprocess.run(command, timeout=args.timeout, preexec_fn=preexec)
        else:
            proc = subprocess.run(command, preexec_fn=preexec)
    except subprocess.TimeoutExpired as exc:
        sys.stderr.write(f"run: timed out after {args.timeout} seconds\n")
        return utils.EXIT_TIMEOUT
    except FileNotFoundError as exc:
        raise utils.ToolError(f"command not found: {command[0]}") from exc
    code = proc.returncode
    if code < 0:
        return utils.EXIT_SIGNAL_BASE + (-code)
    return code


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
