"""Tests for file-oriented producer commands."""

from __future__ import annotations

import bz2
import gzip
import hashlib
import importlib
import lzma
from typing import Any

import pytest

from massuni.utils import EXIT_ERROR, EXIT_FAILURE, EXIT_SUCCESS

list_module = importlib.import_module("massuni.list")
search_module = importlib.import_module("massuni.search")
usage_module = importlib.import_module("massuni.usage")


PRODUCERS = [
    "list",
    "find",
    "resolve",
    "read",
    "search",
    "processes",
    "usage",
    "space",
    "system",
    "user",
    "time",
    "environment",
    "interfaces",
    "connections",
    "mounts",
    "logged-in",
    "checksum",
    "monitor",
]


@pytest.mark.parametrize("name", PRODUCERS)
def test_producer_schemas(cli, table, name: str) -> None:
    code, out, err = cli(name, ["--schema"])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows and all(set(row) == {"field", "type", "description"} for row in rows)


def test_list(cli, table, data_dir, workdir) -> None:
    code, out, err = cli("list", [data_dir])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert [row["name"] for row in rows] == [
        "data.json",
        "empty.txt",
        "notes-link",
        "notes.txt",
        "sub",
        "table.csv",
    ]
    by_name = {row["name"]: row for row in rows}
    assert set(by_name["notes.txt"]) == {
        "name",
        "type",
        "size",
        "modified",
        "mode",
        "owner",
        "group",
    }
    assert by_name["notes.txt"]["type"] == "file"
    assert by_name["sub"]["type"] == "directory"
    assert by_name["notes-link"]["type"] == "symlink"
    code, out, _ = cli("list", ["--reverse", data_dir])
    assert code == EXIT_SUCCESS and table(out)[0]["name"] == "table.csv"
    code, out, _ = cli("list", ["--long", f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and table(out)[0]["name"] == "notes.txt"
    code, _, err = cli("list", [f"{data_dir}/missing"])
    assert code == EXIT_ERROR and "list:" in err
    with open(f"{workdir}/f.txt", "w", encoding="utf-8") as handle:
        handle.write("x")
    code, out, _ = cli("list", ["--quiet", workdir])
    assert code == EXIT_SUCCESS and out == ""


def test_find(cli, table, data_dir) -> None:
    code, out, err = cli("find", [data_dir, "--name", "*.txt"])
    assert code == EXIT_SUCCESS and err == ""
    paths = [row["path"] for row in table(out)]
    assert f"{data_dir}/notes.txt" in paths
    assert f"{data_dir}/sub/nested.txt" in paths
    code, out, _ = cli("find", [data_dir, "--type", "directory"])
    assert code == EXIT_SUCCESS
    assert {row["path"] for row in table(out)} == {data_dir, f"{data_dir}/sub"}
    code, out, _ = cli("find", [data_dir, "--type", "file"])
    assert code == EXIT_SUCCESS
    file_rows = table(out)
    assert file_rows and all(row["type"] == "file" for row in file_rows)
    assert f"{data_dir}/notes.txt" in {row["path"] for row in file_rows}
    assert f"{data_dir}/sub" not in {row["path"] for row in file_rows}
    code, out, _ = cli("find", [data_dir, "--name", "NESTED*", "--ignore-case"])
    assert code == EXIT_SUCCESS and [row["path"] for row in table(out)] == [
        f"{data_dir}/sub/nested.txt"
    ]
    code, out, _ = cli("find", ["--reverse", data_dir, "--type", "symlink"])
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, _, err = cli("find", [data_dir, "--type", "bogus"])
    assert code == EXIT_ERROR and "invalid choice" in err
    code, _, err = cli("find", [f"{data_dir}/missing"])
    assert code == EXIT_ERROR and "find:" in err


def test_resolve(cli, table, data_dir) -> None:
    code, out, err = cli("resolve", [f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and err == ""
    row = table(out)[0]
    assert row["canonical"] == f"{data_dir}/notes.txt"
    assert row["target"] is None
    code, out, _ = cli("resolve", [f"{data_dir}/notes-link"])
    assert code == EXIT_SUCCESS
    row = table(out)[0]
    assert row["canonical"] == f"{data_dir}/notes.txt"
    assert row["target"] == f"{data_dir}/notes.txt"
    code, _, err = cli("resolve", [f"{data_dir}/missing"])
    assert code == EXIT_ERROR and "no such path" in err


def test_read(cli, table, scalar, data_dir, workdir) -> None:
    code, out, err = cli("read", [f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"line": 1, "text": "alpha"},
        {"line": 2, "text": "beta"},
        {"line": 3, "text": "gamma"},
    ]
    code, out, _ = cli("read", ["--string", f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and scalar(out) == "alpha\nbeta\ngamma\n"
    code, out, _ = cli("read", ["--first", "2", f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    code, out, _ = cli("read", ["--last", "1", f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and table(out) == [{"line": 3, "text": "gamma"}]
    code, out, _ = cli("read", ["--reverse", f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and table(out)[0]["text"] == "gamma"
    code, out, _ = cli(
        "read", ["--reverse", "--first", "2", "--string", f"{data_dir}/notes.txt"]
    )
    assert code == EXIT_SUCCESS and scalar(out) == "gamma\nbeta\n"
    for suffix, compress in (
        (".gz", gzip.compress),
        (".bz2", bz2.compress),
        (".xz", lzma.compress),
    ):
        path = f"{workdir}/data.txt{suffix}"
        with open(path, "wb") as handle:
            handle.write(compress(b"one\ntwo\n"))
        code, out, _ = cli("read", ["--string", path])
        assert code == EXIT_SUCCESS and scalar(out) == "one\ntwo\n"
    code, _, err = cli("read")
    assert code == EXIT_ERROR and "missing path" in err
    code, _, err = cli("read", ["--first", "-1", f"{data_dir}/notes.txt"])
    assert code == EXIT_ERROR and "negative" in err
    code, _, err = cli("read", ["--last", "-1", f"{data_dir}/notes.txt"])
    assert code == EXIT_ERROR and "negative" in err
    code, _, err = cli("read", ["--first", "1", "--last", "1", f"{data_dir}/notes.txt"])
    assert code == EXIT_ERROR and "cannot be combined" in err
    code, _, err = cli("read", [f"{data_dir}/missing.txt"])
    assert code == EXIT_ERROR and "read:" in err


def test_search(cli, table, data_dir) -> None:
    code, out, err = cli("search", ["match", f"{data_dir}/sub/nested.txt"])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows == [
        {
            "file": f"{data_dir}/sub/nested.txt",
            "line": 2,
            "column": 4,
            "text": "no match",
        }
    ]
    code, out, _ = cli("search", ["needle", f"{data_dir}/sub/nested.txt"])
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli(
        "search", ["--ignore-case", "needle", f"{data_dir}/sub/nested.txt"]
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    code, out, _ = cli("search", ["--literal", "n.*e", f"{data_dir}/sub/nested.txt"])
    assert code == EXIT_FAILURE and out.startswith("#table\n[]")
    code, out, _ = cli("search", ["--recursive", "--ignore-case", "needle", data_dir])
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    code, out, _ = cli("search", ["--reverse", "match", f"{data_dir}/sub/nested.txt"])
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli("search", ["beta", "-"], stdin="alpha\nbeta\n")
    assert code == EXIT_SUCCESS and table(out)[0]["file"] == "-"
    code, _, err = cli("search", ["x", data_dir])
    assert code == EXIT_ERROR and "use --recursive" in err
    code, _, err = cli("search", ["[", f"{data_dir}/notes.txt"])
    assert code == EXIT_ERROR and "invalid pattern" in err
    code, _, err = cli("search", [])
    assert code == EXIT_ERROR and "missing pattern" in err
    code, _, err = cli("search", ["alpha", f"{data_dir}/missing.txt"])
    assert code == EXIT_ERROR and "search:" in err


def test_checksum(cli, table, data_dir) -> None:
    expected = hashlib.sha256(b"alpha\nbeta\ngamma\n").hexdigest()
    code, out, err = cli("checksum", [f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows == [
        {"path": f"{data_dir}/notes.txt", "algorithm": "sha256", "digest": expected}
    ]
    code, out, _ = cli("checksum", ["--algorithm", "md5", f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS
    assert table(out)[0]["digest"] == hashlib.md5(b"alpha\nbeta\ngamma\n").hexdigest()
    code, out, _ = cli("checksum", [f"{data_dir}/notes.txt", f"{data_dir}/empty.txt"])
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    code, out, _ = cli(
        "checksum", ["--reverse", f"{data_dir}/notes.txt", f"{data_dir}/empty.txt"]
    )
    assert code == EXIT_SUCCESS and table(out)[0]["path"].endswith("empty.txt")
    code, _, err = cli("checksum")
    assert code == EXIT_ERROR and "no paths" in err
    code, _, err = cli("checksum", ["--algorithm", "nope", f"{data_dir}/notes.txt"])
    assert code == EXIT_ERROR and "unknown algorithm" in err
    code, _, err = cli("checksum", [f"{data_dir}/missing.txt"])
    assert code == EXIT_ERROR and "checksum:" in err


def test_usage(cli, table, data_dir, workdir) -> None:
    code, out, err = cli("usage", [f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows == [{"path": f"{data_dir}/notes.txt", "size": 17, "files": 1}]
    code, out, _ = cli("usage", [data_dir])
    assert code == EXIT_SUCCESS
    row = table(out)[0]
    assert row["path"] == data_dir
    assert row["size"] > 0
    assert row["files"] >= 6
    code, out, _ = cli("usage", ["--reverse", f"{data_dir}/notes.txt", data_dir])
    assert code == EXIT_SUCCESS and table(out)[0]["path"] == data_dir
    code, out, _ = cli("usage")
    assert code == EXIT_SUCCESS and table(out)[0]["path"] == "."
    code, _, err = cli("usage", [f"{data_dir}/missing"])
    assert code == EXIT_ERROR and "no such path" in err
    with open(f"{workdir}/f.txt", "w", encoding="utf-8") as handle:
        handle.write("abc")
    code, out, _ = cli("usage", [workdir])
    assert code == EXIT_SUCCESS and table(out)[0]["files"] == 1


def test_list_owner_group_fallback(monkeypatch, cli, table, data_dir) -> None:
    def missing_user(uid: int) -> object:
        raise KeyError(uid)

    def missing_group(gid: int) -> object:
        raise KeyError(gid)

    monkeypatch.setattr(list_module.pwd, "getpwuid", missing_user)
    monkeypatch.setattr(list_module.grp, "getgrgid", missing_group)
    code, out, err = cli("list", [f"{data_dir}/notes.txt"])
    assert code == EXIT_SUCCESS and err == ""
    row = table(out)[0]
    st = list_module.os.lstat(f"{data_dir}/notes.txt")
    assert row["owner"] == str(st.st_uid)
    assert row["group"] == str(st.st_gid)


def test_resolve_missing_path(cli) -> None:
    code, _, err = cli("resolve", [])
    assert code == EXIT_ERROR and "missing path" in err


def test_search_recursive_skips_read_error(monkeypatch, cli, table, workdir) -> None:
    with open(f"{workdir}/bad.txt", "w", encoding="utf-8") as handle:
        handle.write("needle\n")
    with open(f"{workdir}/good.txt", "w", encoding="utf-8") as handle:
        handle.write("needle good\n")

    def fake_read(path: str) -> str:
        if path.endswith("bad.txt"):
            raise OSError("unreadable")
        return "needle good\n"

    monkeypatch.setattr(search_module.utils, "read_file_text", fake_read)
    code, out, err = cli("search", ["--recursive", "needle", workdir])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert len(rows) == 1
    assert rows[0]["file"] == f"{workdir}/good.txt"


def test_usage_skips_lstat_error(monkeypatch, cli, table, workdir) -> None:
    with open(f"{workdir}/good.txt", "w", encoding="utf-8") as handle:
        handle.write("abc")
    with open(f"{workdir}/skip.txt", "w", encoding="utf-8") as handle:
        handle.write("ignored")
    real_lstat = usage_module.os.lstat

    def fake_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        if str(path).endswith("skip.txt"):
            raise OSError("vanished")
        return real_lstat(path, *args, **kwargs)

    monkeypatch.setattr(usage_module.os, "lstat", fake_lstat)
    code, out, err = cli("usage", [workdir])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": workdir, "size": 3, "files": 1}]
