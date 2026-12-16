#!/usr/bin/env python3
"""checksum — compute a cryptographic digest for files.

Replaces md5sum, sha256sum, and cksum. Emits {path, algorithm, digest}
records, one per path. --algorithm chooses the hashlib algorithm
(default sha256). Example: checksum file.txt --algorithm sha256
"""

from __future__ import annotations

import hashlib
from . import utils

SCHEMA = [
    ("path", "path", "the file hashed"),
    ("algorithm", "string", "name of the hash algorithm"),
    ("digest", "string", "hex digest"),
]


def _digest(path: str, algorithm: str) -> str:
    hasher = hashlib.new(algorithm)
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def _main() -> int:
    parser = utils.parser(__doc__)
    parser.add_argument(
        "--algorithm", default="sha256", help="hash algorithm name (default sha256)"
    )
    utils.add_schema_flag(parser)
    parser.add_argument("paths", nargs="*", help="files to hash")
    args = parser.parse_args()
    if args.schema:
        utils.emit(utils.schema_rows(SCHEMA), quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if not args.paths:
        raise utils.DataError("no paths given")
    algorithm = args.algorithm.lower()
    try:
        hashlib.new(algorithm)
    except ValueError as exc:
        raise utils.DataError(f"unknown algorithm: {algorithm}") from exc
    rows = []
    for path in args.paths:
        rows.append(
            {
                "path": path,
                "algorithm": algorithm,
                "digest": _digest(path, algorithm),
            }
        )
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
