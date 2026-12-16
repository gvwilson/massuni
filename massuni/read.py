#!/usr/bin/env python3
"""read — read a file as line records or as one string.

Replaces cat, head, tail, tac, less, and zcat. By default emits a table
of {line, text} records; --string emits the whole file as a scalar
string. --first N and --last N take a slice, and --reverse reverses line
order. Compressed files (gzip, bzip2, xz) are decompressed automatically.
Example: read notes.txt --first 20
"""

from __future__ import annotations

from . import utils

SCHEMA = [
    ("line", "integer", "1-based line number"),
    ("text", "string", "line content without its newline"),
]


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument(
        "--string", action="store_true", help="emit the whole file as one string"
    )
    parser.add_argument("--first", type=int, metavar="N", help="keep the first N lines")
    parser.add_argument("--last", type=int, metavar="N", help="keep the last N lines")
    utils.add_schema_flag(parser)
    parser.add_argument("path", nargs="?", help="file to read")
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if args.path is None:
        raise utils.DataError("missing path")
    if args.first is not None and args.last is not None:
        raise utils.DataError("--first and --last cannot be combined")
    if args.first is not None and args.first < 0:
        raise utils.DataError("--first must not be negative")
    if args.last is not None and args.last < 0:
        raise utils.DataError("--last must not be negative")
    text = utils.read_file_text(args.path)
    lines = text.splitlines()
    indexed = list(enumerate(lines, 1))
    if args.reverse:
        indexed = list(reversed(indexed))
    if args.first is not None:
        indexed = indexed[: args.first]
    if args.last is not None:
        indexed = indexed[-args.last :] if args.last else []
    if args.string:
        plain = [line for _, line in indexed]
        out_text = "\n".join(plain)
        if plain and text.endswith("\n"):
            out_text += "\n"
        utils.emit(out_text, quiet=args.quiet, human=args.human)
    else:
        rows = [{"line": number, "text": line} for number, line in indexed]
        utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
