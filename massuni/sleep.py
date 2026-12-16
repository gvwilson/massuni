#!/usr/bin/env python3
"""sleep — wait for a number of seconds.

Pauses for each given duration in seconds (decimals allowed) and
produces no output. Example: sleep 0.5
"""

from __future__ import annotations

import time
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument("seconds", nargs="+", type=float, help="seconds to sleep")
    args = parser.parse_args()
    for seconds in args.seconds:
        if seconds < 0:
            raise utils.DataError("sleep duration must not be negative")
    for seconds in args.seconds:
        time.sleep(seconds)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
