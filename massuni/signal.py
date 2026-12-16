#!/usr/bin/env python3
"""signal — send a signal to processes by pid or process name.

Replaces kill, killall, and pkill. Each target is a pid (digits) or an
exact executable name matched against running processes. --signal picks
the signal (default TERM; names like HUP, INT, KILL, or numbers work).
Emits a table of signalled processes. Example: signal 12345 --signal TERM
"""

from __future__ import annotations

import os
import signal as signal_module
from . import utils

SCHEMA = [
    ("pid", "integer", "process id"),
    ("name", "string", "matched process name, or null"),
    ("signal", "string", "signal name"),
]


def _parse_signal(text: str) -> tuple[int, str]:
    raw = text.strip()
    if raw.isdigit():
        number = int(raw)
        try:
            return number, signal_module.Signals(number).name
        except ValueError:
            return number, str(number)
    upper = raw.upper()
    name = upper if upper.startswith("SIG") else "SIG" + upper
    member = getattr(signal_module, name, None)
    if isinstance(member, int):
        try:
            canonical = signal_module.Signals(int(member)).name
        except ValueError:
            canonical = name
        return int(member), canonical
    raise utils.DataError(f"unknown signal: {text}")


def _process_name(command: str) -> str:
    parts = command.split()
    if not parts:
        return ""
    return os.path.basename(parts[0])


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument(
        "--signal", default="TERM", help="signal name or number (default TERM)"
    )
    parser.add_argument("targets", nargs="+", help="pids or process names")
    args = parser.parse_args()
    number, canonical = _parse_signal(args.signal)
    processes: list[dict[str, object]] | None = None
    rows = []
    for target in args.targets:
        if target.isdigit():
            pid = int(target)
            if args.interactive and not utils.confirm(
                f"send {canonical} to process {pid}?"
            ):
                continue
            try:
                os.kill(pid, number)
            except ProcessLookupError as exc:
                if args.force:
                    continue
                raise utils.ToolError(f"no such process: {pid}") from exc
            except PermissionError as exc:
                if args.force:
                    continue
                raise utils.ToolError(f"permission denied signalling {pid}") from exc
            rows.append({"pid": pid, "name": None, "signal": canonical})
            continue
        if processes is None:
            processes = utils.process_rows()
        matches = [
            row
            for row in processes
            if _process_name(str(row.get("command", ""))) == target
        ]
        if not matches:
            if args.force:
                continue
            raise utils.ToolError(f"no process named {target}")
        for row in matches:
            pid = int(row["pid"])  # type: ignore[arg-type]
            if args.interactive and not utils.confirm(
                f"send {canonical} to process {pid} ({target})?"
            ):
                continue
            try:
                os.kill(pid, number)
            except (ProcessLookupError, PermissionError) as exc:
                if args.force:
                    continue
                raise utils.ToolError(str(exc)) from exc
            rows.append({"pid": pid, "name": target, "signal": canonical})
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
