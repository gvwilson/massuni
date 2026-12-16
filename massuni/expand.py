#!/usr/bin/env python3
"""expand — decompress .gz, .bz2, .xz, or .zip files.

Replaces gunzip, bunzip2, unxz, and unzip. The format is inferred from
the file name (.gz, .bz2, .xz, .zip) or set with --format; compressed
files expand beside themselves with the suffix removed (--output picks
another path for a single input). Existing outputs need --force or
--interactive. Emits a table of extracted paths. Example: expand notes.txt.gz
"""

from __future__ import annotations

import bz2
import gzip
import lzma
import os
import zipfile
from . import utils

_SUFFIXES = {"gzip": ".gz", "bzip2": ".bz2", "xz": ".xz", "zip": ".zip"}

SCHEMA = [
    ("path", "path", "expanded output path"),
]


def _infer_format(path: str, override: str | None) -> str:
    if override:
        return override
    lower = path.lower()
    if lower.endswith(".gz"):
        return "gzip"
    if lower.endswith(".bz2"):
        return "bzip2"
    if lower.endswith(".xz"):
        return "xz"
    if lower.endswith(".zip"):
        return "zip"
    raise utils.DataError(
        f"cannot determine compression format for {path} (use --format)"
    )


def _output_for(path: str, fmt: str, output_arg: str | None) -> str:
    if output_arg is not None:
        return output_arg
    suffix = _SUFFIXES[fmt]
    if path.lower().endswith(suffix):
        return path[: -len(suffix)]
    raise utils.DataError(f"{path} does not end in {suffix} (use --output)")


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser, utils.schema_rows(SCHEMA))
    parser.add_argument("--format", choices=["gzip", "bzip2", "xz", "zip"])
    parser.add_argument("--output", metavar="PATH", help="output path (single input)")
    parser.add_argument(
        "--remove", action="store_true", help="delete the compressed source"
    )
    parser.add_argument("paths", nargs="+", help="compressed files to expand")
    args = parser.parse_args()
    if args.output is not None and len(args.paths) != 1:
        raise utils.DataError("--output can only be used with a single input")
    rows = []
    for path in args.paths:
        if not os.path.isfile(path):
            raise utils.ToolError(f"no such file: {path}")
        fmt = _infer_format(path, args.format)
        output = _output_for(path, fmt, args.output)
        if os.path.lexists(output):
            if args.interactive:
                if not utils.confirm(f"overwrite {output}?"):
                    continue
            elif not args.force:
                raise utils.ToolError(f"destination exists: {output} (use --force)")
        if fmt == "zip":
            os.makedirs(output, exist_ok=True)
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
                for name in names:
                    utils.safe_extract_path(output, name)
                zf.extractall(output)
            extracted = [
                {"path": os.path.join(output, name)}
                for name in names
                if not name.endswith("/")
            ]
            rows.extend(extracted if extracted else [{"path": output}])
        else:
            opener = {"gzip": gzip.open, "bzip2": bz2.open, "xz": lzma.open}[fmt]
            with opener(path, "rb") as src, open(output, "wb") as dst:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    dst.write(chunk)
            rows.append({"path": output})
        if args.remove:
            os.remove(path)
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
