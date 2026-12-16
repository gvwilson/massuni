#!/usr/bin/env python3
"""to-json — serialize typed data from stdin as JSON.

Reads typed data on stdin and writes a JSON document. Example:
list --schema | select field, type | to-json
"""

from __future__ import annotations

import sys
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    args = parser.parse_args()
    data = utils.read_stdin()
    if not args.quiet:
        sys.stdout.write(utils.to_json_text(data))
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
