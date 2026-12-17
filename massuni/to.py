#!/usr/bin/env python3
"""to — dispatch `to <format>` to the matching serializer.

Supports the two-word pipeline spelling from the README: `to json`,
`to table`, `to csv`, and `to plain` run the corresponding to-<format>
tool with the remaining arguments.
"""

from __future__ import annotations

import importlib
import sys
from . import utils


@utils.entry_point
def main() -> int:
    args = utils.strip_because(sys.argv[1:])
    if not args or args[0] in ("--help", "-h"):
        print(__doc__)
        return utils.EXIT_SUCCESS
    if args[0] == "--version":
        print(f"to {utils.VERSION}")
        return utils.EXIT_SUCCESS
    fmt = args[0]
    modules = {
        "table": "to_table",
        "json": "to_json",
        "csv": "to_csv",
        "plain": "to_plain",
    }
    module_name = modules.get(fmt)
    if module_name is None:
        raise utils.ToolError(f"unknown format: {fmt}")
    module = importlib.import_module(f"massuni.{module_name}")
    saved = sys.argv
    sys.argv = [f"to-{fmt}"] + args[1:]
    try:
        module.main()
    finally:
        sys.argv = saved
    return utils.EXIT_SUCCESS


if __name__ == "__main__":
    main()
