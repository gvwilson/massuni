#!/usr/bin/env python3
"""to-csv — serialize typed data from stdin as CSV.

Reads typed data on stdin and writes CSV with a header row made from the
table's fields. Example: list . | select name, size | to-csv
"""

from __future__ import annotations

import sys
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    args = parser.parse_args()
    data = utils.read_stdin()
    if not args.quiet:
        sys.stdout.write(utils.to_csv_text(data))
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
