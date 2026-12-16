#!/usr/bin/env python3
"""to-table — render typed data as an aligned text table for people.

Reads typed data on stdin and writes a human-readable table (or scalar).
Use --human to render byte quantities with units. Example:
search pattern file | select file, line, text | to-table
"""

from __future__ import annotations

import sys
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    args = parser.parse_args()
    data = utils.read_stdin()
    if not args.quiet:
        sys.stdout.write(utils.render(data, human=args.human) + "\n")
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
