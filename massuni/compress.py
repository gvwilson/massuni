#!/usr/bin/env python3
"""compress — compress files into .gz, .bz2, .xz, or .zip format.

Replaces gzip, bzip2, xz, and zip. --format chooses gzip (default),
bzip2, xz, or zip. Output is written beside each input; existing outputs
need --force (or --interactive), and --remove deletes the source after
compressing. Emits a table of output paths. Example: compress notes.txt
"""

from __future__ import annotations

import bz2
import gzip
import lzma
import os
import shutil
import zipfile
from typing import Any
from . import utils

_SUFFIX = {"gzip": ".gz", "bzip2": ".bz2", "xz": ".xz", "zip": ".zip"}

SCHEMA = [
    ("path", "path", "compressed output path"),
]


def _check_output(path: str, args: Any) -> bool:
    if not os.path.lexists(path):
        return True
    if args.interactive:
        return utils.confirm(f"overwrite {path}?")
    if args.force:
        return True
    raise utils.ToolError(f"destination exists: {path} (use --force)")


def _copy_compressed(source: str, output: str, fmt: str) -> None:
    opener = {"gzip": gzip.open, "bzip2": bz2.open, "xz": lzma.open}[fmt]
    with open(source, "rb") as src, opener(output, "wb") as dst:
        while True:
            chunk = src.read(65536)
            if not chunk:
                break
            dst.write(chunk)


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument(
        "--format",
        choices=["gzip", "bzip2", "xz", "zip"],
        default="gzip",
        help="compression format (default gzip)",
    )
    parser.add_argument(
        "--remove", action="store_true", help="delete the source after compressing"
    )
    parser.add_argument("paths", nargs="+", help="files (or a directory for zip)")
    args = parser.parse_args()
    rows = []
    for path in args.paths:
        if not os.path.lexists(path):
            raise utils.ToolError(f"no such path: {path}")
        is_dir = os.path.isdir(path) and not os.path.islink(path)
        if is_dir and args.format != "zip":
            raise utils.ToolError(
                f"cannot compress a directory as {args.format}: {path}"
            )
        output = path.rstrip("/") + _SUFFIX[args.format]
        if not _check_output(output, args):
            continue
        if args.format == "zip":
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
                if is_dir:
                    base = os.path.basename(path.rstrip("/")) or "archive"
                    zf.writestr(base.rstrip("/") + "/", b"")
                    for root, dirs, files in os.walk(path):
                        dirs.sort()
                        files.sort()
                        for dirname in dirs:
                            full_dir = os.path.join(root, dirname)
                            rel_dir = os.path.join(
                                base, os.path.relpath(full_dir, path)
                            )
                            zf.writestr(rel_dir.rstrip("/") + "/", b"")
                        for name in files:
                            full = os.path.join(root, name)
                            zf.write(
                                full, os.path.join(base, os.path.relpath(full, path))
                            )
                else:
                    zf.write(path, os.path.basename(path.rstrip("/")) or path)
        else:
            _copy_compressed(path, output, args.format)
        if args.remove:
            if is_dir:
                shutil.rmtree(path)
            else:
                os.remove(path)
        rows.append({"path": output})
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
