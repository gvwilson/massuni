#!/usr/bin/env python3
"""echo — emit arguments as a scalar string.

Writes its arguments joined by single spaces as one typed string scalar,
for feeding text into pipelines. Example: echo hello world | to-plain
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.scalar_schema("string", "joined words"))
    parser.add_argument("words", nargs="*", help="words to join with spaces")
    args = parser.parse_args()
    utils.emit(" ".join(args.words), quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
