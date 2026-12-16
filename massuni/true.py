#!/usr/bin/env python3
"""true — exit with a success status and no output.

The companion of false, for scripts that need a status of 0. Any extra
arguments are ignored. Example: true
"""

from __future__ import annotations

from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("args", nargs="*", help="ignored")
    parser.parse_known_args()
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
