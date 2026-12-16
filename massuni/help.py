#!/usr/bin/env python3
"""help — show the tools and what each one does.

Replaces man, apropos, and whatis. With no argument emits a table of
{tool, description} built from each tool's docstring; with a tool name
emits that tool's full docstring as a scalar; with any other word finds
tools whose name or description contains it. Example: help search
"""

from __future__ import annotations

import ast
import os
from . import utils

SCHEMA = [
    ("tool", "string", "tool name"),
    ("description", "string", "one-line tool description"),
]


def _command_name(module_name: str) -> str:
    if module_name == "from_cmd":
        return "from"
    return module_name.replace("_", "-")


def _collect() -> list[tuple[str, str, str]]:
    here = os.path.dirname(os.path.abspath(__file__))
    entries = []
    for filename in sorted(os.listdir(here)):
        if not filename.endswith(".py") or filename.startswith("_"):
            continue
        if filename == "utils.py":
            continue
        path = os.path.join(here, filename)
        if not os.path.isfile(path):
            continue
        module_name = filename[:-3]
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read()
            doc = ast.get_docstring(ast.parse(text)) or ""
        except OSError, SyntaxError:
            continue
        stripped = doc.strip()
        summary = stripped.splitlines()[0] if stripped else "(no description)"
        entries.append((_command_name(module_name), summary, stripped))
    return entries


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("tool", nargs="?", help="tool name to describe, or a keyword")
    args = parser.parse_args()
    entries = _collect()
    if args.schema:
        if args.tool is not None and any(name == args.tool for name, _, _ in entries):
            rows = utils.scalar_schema("string", "tool docstring")
        else:
            rows = utils.schema_rows(SCHEMA)
        utils.emit(rows, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if args.tool is not None:
        for name, _summary, doc in entries:
            if name == args.tool:
                utils.emit(doc, quiet=args.quiet, human=args.human)
                return utils.EXIT_SUCCESS
        keyword = args.tool.casefold()
        matches = [
            {"tool": name, "description": summary}
            for name, summary, doc in entries
            if keyword in name.casefold() or keyword in doc.casefold()
        ]
        if not matches:
            raise utils.ToolError(f"no tool named or matching {args.tool}")
        matches = utils.maybe_reverse(matches, args.reverse)
        utils.emit(matches, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    rows = [{"tool": name, "description": summary} for name, summary, _doc in entries]
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
