"""Tests for archive, compress, and expand commands."""

from __future__ import annotations

import bz2
import gzip
import lzma
import os
import tarfile
import zipfile

import pytest

from massuni.utils import EXIT_ERROR, EXIT_SUCCESS


def write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def test_archive_tar_create_list_extract(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "alpha")
    os.mkdir(f"{workdir}/dir")
    write(f"{workdir}/dir/b.txt", "beta")
    archive = f"{workdir}/out.tar"
    code, out, err = cli("archive", [f"{workdir}/a.txt", "--create", "--file", archive])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": archive, "entries": 1}]
    code, out, _ = cli("archive", ["--list", archive])
    assert code == EXIT_SUCCESS
    assert table(out) == [{"name": "a.txt", "size": 5, "type": "file"}]
    dest = f"{workdir}/extract"
    os.mkdir(dest)
    code, out, _ = cli("archive", ["--extract", archive, "--directory", dest])
    assert code == EXIT_SUCCESS
    assert read(f"{dest}/a.txt") == "alpha"
    assert table(out) == [{"path": f"{dest}/a.txt"}]
    code, out, _ = cli("archive", ["--reverse", "--list", archive])
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli("archive", ["--list", "--file", archive])
    assert code == EXIT_SUCCESS
    assert table(out) == [{"name": "a.txt", "size": 5, "type": "file"}]


def test_archive_tar_list_entry_types(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "alpha")
    os.mkdir(f"{workdir}/dir")
    write(f"{workdir}/dir/b.txt", "beta")
    os.symlink(f"{workdir}/a.txt", f"{workdir}/link.txt")
    archive = f"{workdir}/kinds.tar"
    code, _, err = cli(
        "archive",
        [
            f"{workdir}/a.txt",
            f"{workdir}/dir",
            f"{workdir}/link.txt",
            "--create",
            "--file",
            archive,
        ],
    )
    assert code == EXIT_SUCCESS and err == ""
    code, out, _ = cli("archive", ["--list", archive])
    assert code == EXIT_SUCCESS
    types = {row["name"]: row["type"] for row in table(out)}
    assert types["a.txt"] == "file"
    assert types["dir"] == "directory"
    assert types["link.txt"] == "symlink"


def test_archive_dot_path_default_names(cli, table, workdir, monkeypatch) -> None:
    src = f"{workdir}/folder"
    os.mkdir(src)
    write(f"{src}/a.txt", "alpha")
    monkeypatch.chdir(src)
    dot_archive = f"{workdir}/dot.tar"
    code, out, err = cli("archive", [".", "--create", "--file", dot_archive])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": dot_archive, "entries": 2}]
    code, out, _ = cli("archive", ["--list", dot_archive])
    assert code == EXIT_SUCCESS
    assert {row["name"] for row in table(out)} == {"folder", "folder/a.txt"}
    empty = f"{workdir}/empty"
    os.mkdir(empty)
    monkeypatch.chdir(empty)
    code, out, _ = cli("archive", [".", "--create"])
    assert code == EXIT_SUCCESS and table(out)[0]["path"] == "archive.tar"
    assert os.path.exists(f"{empty}/archive.tar")


def test_archive_compressed_and_formats(cli, table, workdir, monkeypatch) -> None:
    write(f"{workdir}/a.txt", "alpha")
    for suffix, mode_flag in (
        (".tgz", ["--compress"]),
        (".tar.gz", ["--compress"]),
        (".tar.bz2", []),
        (".tar.xz", []),
    ):
        archive = f"{workdir}/out{suffix}"
        code, out, _ = cli(
            "archive",
            [f"{workdir}/a.txt", "--create", "--file", archive, *mode_flag],
        )
        assert code == EXIT_SUCCESS and table(out)[0]["path"] == archive
        code, out, _ = cli("archive", ["--list", archive])
        assert code == EXIT_SUCCESS and table(out)[0]["name"] == "a.txt"
    monkeypatch.chdir(workdir)
    write(f"{workdir}/x.txt", "x")
    code, out, _ = cli("archive", ["x.txt", "--create", "--compress"])
    assert code == EXIT_SUCCESS and table(out)[0]["path"] == "x.txt.tar.gz"
    assert os.path.exists(f"{workdir}/x.txt.tar.gz")


def test_archive_zip_and_symlink_entries(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "alpha")
    os.mkdir(f"{workdir}/dir")
    write(f"{workdir}/dir/b.txt", "beta")
    os.mkdir(f"{workdir}/dir/empty")
    archive = f"{workdir}/out.zip"
    code, out, _ = cli(
        "archive",
        [f"{workdir}/a.txt", f"{workdir}/dir", "--create", "--file", archive],
    )
    assert code == EXIT_SUCCESS
    entries = table(out)[0]["entries"]
    assert entries >= 4
    code, out, _ = cli("archive", ["--list", archive])
    assert code == EXIT_SUCCESS
    names = {row["name"]: row["type"] for row in table(out)}
    assert names["a.txt"] == "file"
    assert names["dir/"] == "directory"
    dest = f"{workdir}/zipped"
    os.mkdir(dest)
    code, out, _ = cli("archive", ["--extract", archive, "--directory", dest])
    assert code == EXIT_SUCCESS
    assert read(f"{dest}/a.txt") == "alpha"
    assert read(f"{dest}/dir/b.txt") == "beta"
    assert os.path.isdir(f"{dest}/dir/empty")


def test_archive_overwrite_and_errors(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "alpha")
    archive = f"{workdir}/out.tar"
    with open(archive, "w", encoding="utf-8") as handle:
        handle.write("old")
    code, _, err = cli("archive", [f"{workdir}/a.txt", "--create", "--file", archive])
    assert code == EXIT_ERROR and "destination exists" in err
    code, _, err = cli(
        "archive",
        ["--interactive", f"{workdir}/a.txt", "--create", "--file", archive],
        stdin="n\n",
    )
    assert code == EXIT_SUCCESS and "overwrite" in err
    code, out, _ = cli(
        "archive", ["--force", f"{workdir}/a.txt", "--create", "--file", archive]
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, _, err = cli("archive", ["--create"])
    assert code == EXIT_ERROR and "needs at least one path" in err
    code, _, err = cli(
        "archive", [f"{workdir}/missing", "--create", "--file", f"{workdir}/m.tar"]
    )
    assert code == EXIT_ERROR and "no such path" in err
    code, _, err = cli("archive", ["--extract"])
    assert code == EXIT_ERROR and "needs an archive" in err
    code, _, err = cli("archive", ["--list"])
    assert code == EXIT_ERROR and "needs an archive" in err
    code, _, err = cli("archive", ["--extract", f"{workdir}/missing.tar"])
    assert code == EXIT_ERROR and "no such archive" in err
    code, _, err = cli("archive", ["--list", f"{workdir}/missing.tar"])
    assert code == EXIT_ERROR and "no such archive" in err
    code, _, err = cli("archive", [f"{workdir}/a.txt"])
    assert code == EXIT_ERROR and "choose one" in err
    code, _, err = cli("archive", ["--create", "--extract", f"{workdir}/a.txt"])
    assert code == EXIT_ERROR and "not allowed" in err


def test_archive_rejects_traversal(cli, workdir) -> None:
    archive = f"{workdir}/evil.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../evil.txt", "bad")
    dest = f"{workdir}/dest"
    os.mkdir(dest)
    code, _, err = cli("archive", ["--extract", archive, "--directory", dest])
    assert code == EXIT_ERROR and "unsafe archive member" in err
    tar_archive = f"{workdir}/evil.tar"
    with tarfile.open(tar_archive, "w") as tf:
        info = tarfile.TarInfo("../evil.txt")
        info.size = 0
        tf.addfile(info)
    code, _, err = cli("archive", ["--extract", tar_archive, "--directory", dest])
    assert code == EXIT_ERROR and "unsafe archive member" in err


def test_compress_formats_and_remove(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "hello world")
    for suffix in (".gz", ".bz2", ".xz"):
        write(f"{workdir}/a.txt{suffix}", "stale")
    for fmt, suffix in (
        ("gzip", ".gz"),
        ("bzip2", ".bz2"),
        ("xz", ".xz"),
    ):
        path = f"{workdir}/a.txt"
        out_path = f"{workdir}/a.txt{suffix}"
        if os.path.exists(out_path):
            os.remove(out_path)
        code, out, err = cli("compress", ["--format", fmt, path])
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == [{"path": out_path}]
        with open(out_path, "rb") as handle:
            raw = handle.read()
        if fmt == "gzip":
            assert gzip.decompress(raw) == b"hello world"
        elif fmt == "bzip2":
            assert bz2.decompress(raw) == b"hello world"
        else:
            assert lzma.decompress(raw) == b"hello world"
    code, out, _ = cli("compress", ["--format", "zip", f"{workdir}/a.txt"])
    assert code == EXIT_SUCCESS and table(out)[0]["path"].endswith(".zip")
    with zipfile.ZipFile(f"{workdir}/a.txt.zip") as zf:
        assert zf.read("a.txt") == b"hello world"
    code, out, _ = cli("compress", ["--force", "--remove", f"{workdir}/a.txt"])
    assert code == EXIT_SUCCESS and not os.path.exists(f"{workdir}/a.txt")
    assert os.path.exists(f"{workdir}/a.txt.gz")
    os.mkdir(f"{workdir}/d")
    os.mkdir(f"{workdir}/d/sub")
    write(f"{workdir}/d/f.txt", "data")
    write(f"{workdir}/d/sub/g.txt", "nested")
    code, out, _ = cli("compress", ["--format", "zip", f"{workdir}/d"])
    assert code == EXIT_SUCCESS and table(out)[0]["path"] == f"{workdir}/d.zip"
    with zipfile.ZipFile(f"{workdir}/d.zip") as zf:
        assert zf.read("d/f.txt") == b"data"
        assert zf.read("d/sub/g.txt") == b"nested"
        assert "d/sub/" in zf.namelist()
    code, out, _ = cli(
        "compress", ["--force", "--format", "zip", "--remove", f"{workdir}/d"]
    )
    assert code == EXIT_SUCCESS and not os.path.exists(f"{workdir}/d")


def test_compress_errors(cli, workdir) -> None:
    write(f"{workdir}/a.txt", "x")
    code, _, err = cli("compress", [f"{workdir}/missing"])
    assert code == EXIT_ERROR and "no such path" in err
    os.mkdir(f"{workdir}/d")
    code, _, err = cli("compress", [f"{workdir}/d"])
    assert code == EXIT_ERROR and "cannot compress a directory" in err
    write(f"{workdir}/a.txt.gz", "existing")
    code, _, err = cli("compress", [f"{workdir}/a.txt"])
    assert code == EXIT_ERROR and "destination exists" in err
    code, _, err = cli("compress", ["--interactive", f"{workdir}/a.txt"], stdin="n\n")
    assert code == EXIT_SUCCESS and "overwrite" in err
    code, out, _ = cli("compress", ["--force", "--reverse", f"{workdir}/a.txt"])
    assert code == EXIT_SUCCESS and out.startswith("#table")
    code, _, err = cli("compress", ["--format", "bogus", f"{workdir}/a.txt"])
    assert code == EXIT_ERROR and "invalid choice" in err


def test_expand_formats_and_options(cli, table, workdir) -> None:
    payload = b"content"
    gz_path = f"{workdir}/a.gz"
    bz_path = f"{workdir}/b.bz2"
    xz_path = f"{workdir}/c.xz"
    with open(gz_path, "wb") as handle:
        handle.write(gzip.compress(payload))
    with open(bz_path, "wb") as handle:
        handle.write(bz2.compress(payload))
    with open(xz_path, "wb") as handle:
        handle.write(lzma.compress(payload))
    for src, dst in (
        (gz_path, f"{workdir}/a"),
        (bz_path, f"{workdir}/b"),
        (xz_path, f"{workdir}/c"),
    ):
        code, out, err = cli("expand", [src])
        assert code == EXIT_SUCCESS and err == ""
        assert table(out) == [{"path": dst}]
        with open(dst, "rb") as handle:
            assert handle.read() == payload
    code, out, _ = cli("expand", ["--output", f"{workdir}/custom", "--force", gz_path])
    assert code == EXIT_SUCCESS and table(out) == [{"path": f"{workdir}/custom"}]
    zip_path = f"{workdir}/data.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("x.txt", "x")
    code, out, _ = cli("expand", [zip_path])
    assert code == EXIT_SUCCESS and table(out) == [{"path": f"{workdir}/data/x.txt"}]
    code, out, _ = cli("expand", ["--force", "--remove", gz_path])
    assert code == EXIT_SUCCESS and not os.path.exists(gz_path)
    code, out, _ = cli(
        "expand", ["--reverse", "--force", "--output", f"{workdir}/r", bz_path]
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    raw_gz_path = f"{workdir}/noext"
    with open(raw_gz_path, "wb") as handle:
        handle.write(gzip.compress(b"more"))
    code, out, _ = cli(
        "expand", ["--format", "gzip", "--output", f"{workdir}/named", raw_gz_path]
    )
    assert code == EXIT_SUCCESS and table(out) == [{"path": f"{workdir}/named"}]
    raw_bz_path = f"{workdir}/nobz"
    with open(raw_bz_path, "wb") as handle:
        handle.write(bz2.compress(b"more bz"))
    code, out, _ = cli(
        "expand",
        ["--format", "bzip2", "--output", f"{workdir}/named_bz", raw_bz_path],
    )
    assert code == EXIT_SUCCESS and table(out) == [{"path": f"{workdir}/named_bz"}]
    with open(f"{workdir}/named_bz", "rb") as handle:
        assert handle.read() == b"more bz"
    raw_xz_path = f"{workdir}/noxz"
    with open(raw_xz_path, "wb") as handle:
        handle.write(lzma.compress(b"more xz"))
    code, out, _ = cli(
        "expand",
        ["--format", "xz", "--output", f"{workdir}/named_xz", raw_xz_path],
    )
    assert code == EXIT_SUCCESS and table(out) == [{"path": f"{workdir}/named_xz"}]
    with open(f"{workdir}/named_xz", "rb") as handle:
        assert handle.read() == b"more xz"
    raw_zip_path = f"{workdir}/nozip"
    with zipfile.ZipFile(raw_zip_path, "w") as zf:
        zf.writestr("inside.txt", "zipped")
    code, out, _ = cli(
        "expand",
        ["--format", "zip", "--output", f"{workdir}/named_zip", raw_zip_path],
    )
    assert code == EXIT_SUCCESS and table(out) == [
        {"path": f"{workdir}/named_zip/inside.txt"}
    ]
    with open(f"{workdir}/named_zip/inside.txt", "rb") as handle:
        assert handle.read() == b"zipped"


def test_expand_errors(cli, workdir) -> None:
    code, _, err = cli("expand", [f"{workdir}/missing.gz"])
    assert code == EXIT_ERROR and "no such file" in err
    write(f"{workdir}/plain.txt", "x")
    code, _, err = cli("expand", [f"{workdir}/plain.txt"])
    assert code == EXIT_ERROR and "cannot determine" in err
    code, _, err = cli("expand", ["--format", "gzip", f"{workdir}/plain.txt"])
    assert code == EXIT_ERROR and "does not end in .gz" in err
    gz_path = f"{workdir}/a.txt.gz"
    with open(gz_path, "wb") as handle:
        handle.write(gzip.compress(b"x"))
    write(f"{workdir}/a.txt", "existing")
    code, _, err = cli("expand", [gz_path])
    assert code == EXIT_ERROR and "destination exists" in err
    code, _, err = cli("expand", ["--interactive", gz_path], stdin="n\n")
    assert code == EXIT_SUCCESS and "overwrite" in err
    code, _, err = cli("expand", ["--output", f"{workdir}/o", gz_path, gz_path])
    assert code == EXIT_ERROR and "single input" in err
    code, _, err = cli("expand", ["--format", "bogus", gz_path])
    assert code == EXIT_ERROR and "invalid choice" in err
    evil = f"{workdir}/evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../escape", "bad")
    code, _, err = cli("expand", [evil])
    assert code == EXIT_ERROR and "unsafe archive member" in err
