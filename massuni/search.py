#!/usr/bin/env python3
"""search — search files or stdin for a pattern.

Replaces grep, egrep, fgrep, and zgrep. Emits {file, line, column, text}
records, one per matching line. The pattern is a regular expression
unless --literal is given; --ignore-case and --recursive behave as
everywhere. Exits 0 when there are matches and 1 when there are none.
Example: search foo --recursive --ignore-case
"""

from __future__ import annotations

import os
import re
import sys
from typing import Iterator
from . import utils

SCHEMA = [
    ("file", "path", "file the match came from"),
    ("line", "integer", "1-based line number"),
    ("column", "integer", "1-based column of the first match"),
    ("text", "string", "full matching line without its newline"),
]


def _iter_targets(paths: list[str], recursive: bool) -> Iterator[tuple[str, str]]:
    for path in paths:
        if path == "-":
            yield "-", sys.stdin.read()
        elif os.path.isdir(path):
            if not recursive:
                raise utils.DataError(f"{path} is a directory (use --recursive)")
            for root, dirs, files in os.walk(path):
                dirs.sort()
                files.sort()
                for name in files:
                    full = os.path.join(root, name)
                    try:
                        yield full, utils.read_file_text(full)
                    except OSError:
                        continue
        else:
            yield path, utils.read_file_text(path)


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument(
        "--literal", action="store_true", help="treat the pattern as literal text"
    )
    utils.add_schema_flag(parser)
    parser.add_argument(
        "pattern", nargs="?", help="regular expression (or literal text)"
    )
    parser.add_argument("paths", nargs="*", help="files or directories (default: .)")
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if args.pattern is None:
        raise utils.DataError("missing pattern")
    pattern = re.escape(args.pattern) if args.literal else args.pattern
    flags = re.IGNORECASE if args.ignore_case else 0
    try:
        regex = re.compile(pattern, flags)
    except re.error as exc:
        raise utils.DataError(f"invalid pattern: {exc}") from exc
    paths = list(args.paths) if args.paths else ["."]
    rows = []
    for path, text in _iter_targets(paths, args.recursive):
        for number, line in enumerate(text.splitlines(), 1):
            match = regex.search(line)
            if match:
                rows.append(
                    {
                        "file": path,
                        "line": number,
                        "column": match.start() + 1,
                        "text": line,
                    }
                )
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS if rows else utils.EXIT_FAILURE


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
