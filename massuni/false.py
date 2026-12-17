#!/usr/bin/env python3
"""false — exit with a failure status and no output.

The companion of true, for scripts that need a status of 1. Any extra
arguments are ignored. Example: false
"""

from __future__ import annotations

from . import utils


@utils.entry_point
def main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("args", nargs="*", help="ignored")
    parser.parse_known_args()
    return utils.EXIT_FAILURE


if __name__ == "__main__":
    main()
