#!/usr/bin/env python3
"""archive — create, extract, or list tar and zip archives.

Replaces tar, cpio, and zip. Use one of --create, --extract, or --list.
On create, --file names the archive (default: derived from the first
path) and --compress gzips a tar archive; on extract, --directory sets
the destination. Extraction refuses members that escape the destination.
Example: archive project --create --compress
"""

from __future__ import annotations

import argparse
import os
import tarfile
import zipfile
from typing import Literal
from . import utils

SCHEMA_CREATE = [
    ("path", "path", "created archive path"),
    ("entries", "integer", "number of archive members"),
]
SCHEMA_EXTRACT = [
    ("path", "path", "extracted path"),
]
SCHEMA_LIST = [
    ("name", "string", "archive member name"),
    ("size", "bytes", "uncompressed size in bytes"),
    ("type", "string", "file, directory, or symlink"),
]


def _tar_mode(path: str, compress: bool) -> Literal["w", "w:gz", "w:bz2", "w:xz"]:
    lower = path.lower()
    if lower.endswith((".tar.gz", ".tgz")):
        return "w:gz"
    if lower.endswith((".tar.bz2", ".tbz2", ".tbz")):
        return "w:bz2"
    if lower.endswith((".tar.xz", ".txz")):
        return "w:xz"
    return "w:gz" if compress else "w"


def _archive_path(args: argparse.Namespace, need_paths: bool) -> str | None:
    if args.file:  # type: ignore[attr-defined]
        return args.file  # type: ignore[attr-defined]
    paths = args.paths  # type: ignore[attr-defined]
    if not need_paths and paths:
        return paths[0]
    return None


def _create(args: argparse.Namespace) -> dict[str, object] | None:
    paths = list(args.paths)  # type: ignore[attr-defined]
    if not paths:
        raise utils.DataError("archive --create needs at least one path")
    archive = args.file  # type: ignore[attr-defined]
    if archive is None:
        first = paths[0].rstrip("/") or "archive"
        base = os.path.basename(first)
        if base in ("", ".", ".."):
            base = "archive"
        archive = base + (".tar.gz" if args.compress else ".tar")  # type: ignore[attr-defined]
    if os.path.lexists(archive):
        if args.interactive:  # type: ignore[attr-defined]
            if not utils.confirm(f"overwrite {archive}?"):
                return None
        elif not args.force:  # type: ignore[attr-defined]
            raise utils.ToolError(f"destination exists: {archive} (use --force)")
    for path in paths:
        if not os.path.lexists(path):
            raise utils.ToolError(f"no such path: {path}")
    if str(archive).lower().endswith(".zip"):
        entries = 0
        with zipfile.ZipFile(str(archive), "w", zipfile.ZIP_DEFLATED) as zf:
            for path in paths:
                if os.path.isdir(path) and not os.path.islink(path):
                    base = os.path.basename(path.rstrip("/")) or "archive"
                    zf.writestr(base.rstrip("/") + "/", b"")
                    entries += 1
                    for root, dirs, files in os.walk(path):
                        dirs.sort()
                        files.sort()
                        for dirname in dirs:
                            full_dir = os.path.join(root, dirname)
                            rel_dir = os.path.join(
                                base, os.path.relpath(full_dir, path)
                            )
                            zf.writestr(rel_dir.rstrip("/") + "/", b"")
                            entries += 1
                        for name in files:
                            full = os.path.join(root, name)
                            rel = os.path.join(base, os.path.relpath(full, path))
                            zf.write(full, rel)
                            entries += 1
                else:
                    zf.write(path, os.path.basename(path.rstrip("/")) or path)
                    entries += 1
        return {"path": archive, "entries": entries}
    mode = _tar_mode(str(archive), bool(args.compress))  # type: ignore[attr-defined]
    with tarfile.open(str(archive), mode) as tf:
        for path in paths:
            normalized = os.path.normpath(path)
            if os.path.isabs(normalized):
                arcname = os.path.basename(normalized)
            else:
                arcname = normalized.lstrip("/")
            if arcname in ("", "."):
                arcname = os.path.basename(os.path.abspath(path)) or "archive"
            tf.add(path, arcname=arcname)
        entries = len(tf.getmembers())
    return {"path": archive, "entries": entries}


def _extract(args: argparse.Namespace) -> list[dict[str, str]]:
    archive = _archive_path(args, need_paths=False)
    if archive is None:
        raise utils.DataError(
            "archive --extract needs an archive (use --file or give a path)"
        )
    if not os.path.isfile(archive):
        raise utils.ToolError(f"no such archive: {archive}")
    dest = args.directory or "."  # type: ignore[attr-defined]
    os.makedirs(dest, exist_ok=True)
    extracted: list[dict[str, str]] = []
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zf:
            names = zf.namelist()
            for name in names:
                utils.safe_extract_path(dest, name)
            zf.extractall(dest)
        for name in names:
            if not name.endswith("/"):
                extracted.append({"path": os.path.join(dest, name)})
    else:
        with tarfile.open(archive, "r:*") as tf:
            members = tf.getmembers()
            for member in members:
                utils.safe_extract_path(dest, member.name)
            tf.extractall(dest)
        for member in members:
            if member.isfile() or member.issym() or member.islnk():
                extracted.append({"path": os.path.join(dest, member.name)})
    return extracted


def _list(args: argparse.Namespace) -> list[dict[str, object]]:
    archive = _archive_path(args, need_paths=False)
    if archive is None:
        raise utils.DataError(
            "archive --list needs an archive (use --file or give a path)"
        )
    if not os.path.isfile(archive):
        raise utils.ToolError(f"no such archive: {archive}")
    rows: list[dict[str, object]] = []
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                rows.append(
                    {
                        "name": info.filename,
                        "size": info.file_size,
                        "type": "directory" if info.is_dir() else "file",
                    }
                )
    else:
        with tarfile.open(archive, "r:*") as tf:
            for member in tf.getmembers():
                if member.isdir():
                    kind = "directory"
                elif member.issym() or member.islnk():
                    kind = "symlink"
                else:
                    kind = "file"
                rows.append({"name": member.name, "size": member.size, "type": kind})
    return rows


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    operations = parser.add_mutually_exclusive_group()
    operations.add_argument("--create", action="store_true", help="create an archive")
    operations.add_argument("--extract", action="store_true", help="extract an archive")
    operations.add_argument("--list", action="store_true", help="list archive members")
    parser.add_argument("--file", help="archive file name")
    parser.add_argument(
        "--compress", action="store_true", help="compress the archive (gzip for tar)"
    )
    parser.add_argument(
        "--directory", metavar="DIR", help="destination directory for --extract"
    )
    parser.add_argument(
        "paths", nargs="*", help="paths to archive, or the archive path"
    )
    args = parser.parse_args()
    if args.schema:
        if args.create:
            rows = utils.schema_rows(SCHEMA_CREATE)
        elif args.extract:
            rows = utils.schema_rows(SCHEMA_EXTRACT)
        elif args.list:
            rows = utils.schema_rows(SCHEMA_LIST)
        else:
            raise utils.DataError("choose one of --create, --extract, or --list")
        utils.emit(rows, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if not (args.create or args.extract or args.list):
        raise utils.DataError("choose one of --create, --extract, or --list")
    if args.create:
        row = _create(args)
        rows: list[dict[str, object]] = [row] if row is not None else []
    elif args.extract:
        rows = list(_extract(args))
    else:
        rows = _list(args)
    rows = utils.maybe_reverse(rows, args.reverse)
    utils.emit(rows, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
