#!/usr/bin/env python3
"""to-plain — serialize typed data as one field value per line.

Reads typed data on stdin and writes plain text for text pipelines. A
single-field table needs no option; a wider table takes --field NAME.
Example: list . | select name | to-plain
"""

from __future__ import annotations

import sys
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("--field", help="field to write, one value per line")
    args = parser.parse_args()
    data = utils.read_stdin()
    if not args.quiet:
        sys.stdout.write(utils.to_plain_text(data, field=args.field))
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
