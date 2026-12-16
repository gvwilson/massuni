#!/usr/bin/env python3
"""from — dispatch `from <format>` to the matching parser.

Supports the two-word spelling `from json` and `from csv`, running the
corresponding from-<format> tool with the remaining arguments.
"""

from __future__ import annotations

import importlib
import sys
from . import utils


def _main() -> int:
    args = sys.argv[1:]
    if not args or args[0] in ("--help", "-h"):
        print(__doc__)
        return utils.EXIT_SUCCESS
    if args[0] == "--version":
        print(f"from {utils.VERSION}")
        return utils.EXIT_SUCCESS
    fmt = args[0]
    modules = {"json": "from_json", "csv": "from_csv"}
    module_name = modules.get(fmt)
    if module_name is None:
        raise utils.ToolError(f"unknown format: {fmt}")
    module = importlib.import_module(f"massuni.{module_name}")
    saved = sys.argv
    sys.argv = [f"from-{fmt}"] + args[1:]
    try:
        module.main()
    finally:
        sys.argv = saved
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
