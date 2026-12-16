"""Tests for file and directory operation commands."""

from __future__ import annotations

import os
import stat

import pytest

from massuni.utils import EXIT_ERROR, EXIT_SUCCESS


def write(path: str, text: str = "hello") -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def test_go(cli, scalar, data_dir, workdir) -> None:
    code, out, err = cli("go", [workdir])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out).endswith(workdir)
    write(f"{workdir}/f.txt")
    code, _, err = cli("go", [f"{workdir}/f.txt"])
    assert code == EXIT_ERROR and "not a directory" in err
    code, _, err = cli("go", [f"{workdir}/missing"])
    assert code == EXIT_ERROR and "no such directory" in err


def test_copy_file(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "one")
    code, out, err = cli("copy", [f"{workdir}/a.txt", f"{workdir}/b.txt"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": f"{workdir}/b.txt"}]
    assert read(f"{workdir}/b.txt") == "one"
    os.mkdir(f"{workdir}/dir")
    code, out, _ = cli("copy", [f"{workdir}/a.txt", f"{workdir}/dir"])
    assert code == EXIT_SUCCESS
    assert table(out) == [{"path": f"{workdir}/dir/a.txt"}]
    assert read(f"{workdir}/dir/a.txt") == "one"
    code, out, _ = cli(
        "copy", ["--reverse", "--force", f"{workdir}/a.txt", f"{workdir}/dir"]
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, _, err = cli("copy", [f"{workdir}/a.txt"])
    assert code == EXIT_ERROR and "usage" in err
    code, _, err = cli("copy", ["--force", f"{workdir}/a.txt", f"{workdir}/b.txt"])
    assert code == EXIT_SUCCESS and err == ""


def test_copy_errors_and_overwrite(cli, workdir) -> None:
    write(f"{workdir}/a.txt", "new")
    write(f"{workdir}/b.txt", "old")
    code, _, err = cli("copy", [f"{workdir}/a.txt", f"{workdir}/b.txt"])
    assert code == EXIT_ERROR and "destination exists" in err
    assert read(f"{workdir}/b.txt") == "old"
    code, _, err = cli(
        "copy", ["--interactive", f"{workdir}/a.txt", f"{workdir}/b.txt"], stdin="n\n"
    )
    assert code == EXIT_SUCCESS and "overwrite" in err
    assert read(f"{workdir}/b.txt") == "old"
    code, out, _ = cli(
        "copy", ["--interactive", f"{workdir}/a.txt", f"{workdir}/b.txt"], stdin="y\n"
    )
    assert code == EXIT_SUCCESS and read(f"{workdir}/b.txt") == "new"
    code, _, err = cli("copy", [f"{workdir}/missing", f"{workdir}/c.txt"])
    assert code == EXIT_ERROR and "no such path" in err
    write(f"{workdir}/x.txt")
    code, _, err = cli("copy", [f"{workdir}/a.txt", f"{workdir}/x.txt", f"{workdir}/y"])
    assert code == EXIT_ERROR and "several" in err
    os.mkdir(f"{workdir}/target")
    os.mkdir(f"{workdir}/target/a.txt")
    code, out, _ = cli("copy", ["--force", f"{workdir}/a.txt", f"{workdir}/target"])
    assert code == EXIT_SUCCESS
    assert os.path.isfile(f"{workdir}/target/a.txt")
    assert read(f"{workdir}/target/a.txt") == "new"


def test_copy_directories(cli, table, workdir) -> None:
    os.mkdir(f"{workdir}/src")
    write(f"{workdir}/src/a.txt", "a")
    code, _, err = cli("copy", [f"{workdir}/src", f"{workdir}/dst"])
    assert code == EXIT_ERROR and "use --recursive" in err
    code, out, err = cli("copy", ["--recursive", f"{workdir}/src", f"{workdir}/dst"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": f"{workdir}/dst"}]
    assert read(f"{workdir}/dst/a.txt") == "a"
    code, out, _ = cli(
        "copy", ["--recursive", "--force", f"{workdir}/src", f"{workdir}/dst"]
    )
    assert code == EXIT_SUCCESS
    os.mkdir(f"{workdir}/src2")
    write(f"{workdir}/src2/b.txt", "b")
    write(f"{workdir}/dst2", "file")
    code, out, _ = cli(
        "copy", ["--recursive", "--force", f"{workdir}/src2", f"{workdir}/dst2"]
    )
    assert code == EXIT_SUCCESS and read(f"{workdir}/dst2/b.txt") == "b"
    code, out, _ = cli(
        "copy", ["--reverse", "--recursive", f"{workdir}/src", f"{workdir}/dst3"]
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    os.mkdir(f"{workdir}/into")
    os.mkdir(f"{workdir}/into/src")
    write(f"{workdir}/src/c.txt", "c")
    code, out, _ = cli(
        "copy", ["--recursive", "--force", f"{workdir}/src", f"{workdir}/into"]
    )
    assert code == EXIT_SUCCESS
    assert table(out) == [{"path": f"{workdir}/into/src"}]
    assert read(f"{workdir}/into/src/a.txt") == "a"
    assert read(f"{workdir}/into/src/c.txt") == "c"


def test_move(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "data")
    code, out, err = cli("move", [f"{workdir}/a.txt", f"{workdir}/b.txt"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": f"{workdir}/b.txt"}]
    assert not os.path.exists(f"{workdir}/a.txt")
    assert read(f"{workdir}/b.txt") == "data"
    os.mkdir(f"{workdir}/dir")
    write(f"{workdir}/c.txt", "more")
    code, out, _ = cli("move", [f"{workdir}/c.txt", f"{workdir}/dir"])
    assert code == EXIT_SUCCESS and table(out) == [{"path": f"{workdir}/dir/c.txt"}]
    write(f"{workdir}/x.txt", "x")
    write(f"{workdir}/y.txt", "y")
    code, _, err = cli(
        "move", [f"{workdir}/x.txt", f"{workdir}/y.txt", f"{workdir}/nope"]
    )
    assert code == EXIT_ERROR and "directory" in err
    os.mkdir(f"{workdir}/dest")
    code, out, _ = cli(
        "move", [f"{workdir}/x.txt", f"{workdir}/y.txt", f"{workdir}/dest"]
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 2
    code, _, err = cli("move", [f"{workdir}/missing", f"{workdir}/z"])
    assert code == EXIT_ERROR and "no such path" in err
    code, _, err = cli("move", [workdir])
    assert code == EXIT_ERROR and "usage" in err


def test_move_overwrite(cli, workdir) -> None:
    write(f"{workdir}/a.txt", "new")
    write(f"{workdir}/b.txt", "old")
    code, _, err = cli("move", [f"{workdir}/a.txt", f"{workdir}/b.txt"])
    assert code == EXIT_ERROR and "destination exists" in err
    code, _, err = cli(
        "move", ["--interactive", f"{workdir}/a.txt", f"{workdir}/b.txt"], stdin="n\n"
    )
    assert code == EXIT_SUCCESS and read(f"{workdir}/b.txt") == "old"
    code, _, err = cli(
        "move", ["--interactive", f"{workdir}/a.txt", f"{workdir}/b.txt"], stdin="y\n"
    )
    assert code == EXIT_SUCCESS and read(f"{workdir}/b.txt") == "new"
    write(f"{workdir}/c.txt", "fresh")
    write(f"{workdir}/d.txt", "stale")
    code, _, err = cli("move", ["--force", f"{workdir}/c.txt", f"{workdir}/d.txt"])
    assert code == EXIT_SUCCESS and read(f"{workdir}/d.txt") == "fresh"
    os.mkdir(f"{workdir}/d1")
    os.mkdir(f"{workdir}/d2")
    os.mkdir(f"{workdir}/d2/d1")
    write(f"{workdir}/d2/d1/old.txt", "old")
    code, _, _ = cli("move", ["--force", f"{workdir}/d1", f"{workdir}/d2"])
    assert code == EXIT_SUCCESS and os.path.isdir(f"{workdir}/d2/d1")
    assert not os.path.exists(f"{workdir}/d2/d1/old.txt")


def test_remove(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt")
    code, out, err = cli("remove", [f"{workdir}/a.txt"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": f"{workdir}/a.txt"}]
    assert not os.path.exists(f"{workdir}/a.txt")
    os.mkdir(f"{workdir}/empty")
    code, out, _ = cli("remove", [f"{workdir}/empty"])
    assert code == EXIT_SUCCESS and table(out) == [{"path": f"{workdir}/empty"}]
    os.mkdir(f"{workdir}/full")
    write(f"{workdir}/full/f.txt")
    code, _, err = cli("remove", [f"{workdir}/full"])
    assert code == EXIT_ERROR and "use --recursive" in err
    code, out, _ = cli("remove", ["--recursive", f"{workdir}/full"])
    assert code == EXIT_SUCCESS and not os.path.exists(f"{workdir}/full")
    code, out, _ = cli("remove", ["--force", f"{workdir}/missing"])
    assert code == EXIT_SUCCESS and table(out) == []
    code, _, err = cli("remove", [f"{workdir}/missing"])
    assert code == EXIT_ERROR and "no such path" in err
    write(f"{workdir}/keep.txt")
    code, out, err = cli(
        "remove", ["--interactive", f"{workdir}/keep.txt"], stdin="n\n"
    )
    assert code == EXIT_SUCCESS and os.path.exists(f"{workdir}/keep.txt")
    assert "remove" in err
    code, out, _ = cli("remove", ["--interactive", f"{workdir}/keep.txt"], stdin="y\n")
    assert code == EXIT_SUCCESS and not os.path.exists(f"{workdir}/keep.txt")
    write(f"{workdir}/r1.txt")
    write(f"{workdir}/r2.txt")
    code, out, _ = cli(
        "remove",
        ["--reverse", f"{workdir}/r1.txt", f"{workdir}/r2.txt"],
    )
    assert code == EXIT_SUCCESS and table(out)[0]["path"].endswith("r2.txt")


def test_create(cli, table, workdir) -> None:
    code, out, err = cli("create", [f"{workdir}/a.txt"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": f"{workdir}/a.txt", "type": "file"}]
    assert read(f"{workdir}/a.txt") == ""
    code, out, _ = cli("create", ["--directory", f"{workdir}/d1/d2"])
    assert code == EXIT_SUCCESS
    assert table(out)[0]["type"] == "directory"
    assert os.path.isdir(f"{workdir}/d1/d2")
    code, out, _ = cli("create", ["--temporary", workdir])
    assert code == EXIT_SUCCESS
    temp_path = table(out)[0]["path"]
    assert temp_path.startswith(workdir)
    assert os.path.isfile(temp_path)
    code, out, _ = cli("create", ["--temporary", "--directory", workdir])
    assert code == EXIT_SUCCESS
    dir_path = table(out)[0]["path"]
    assert dir_path.startswith(workdir)
    assert os.path.isdir(dir_path)
    code, out, _ = cli("create", ["--reverse", f"{workdir}/b.txt", f"{workdir}/c.txt"])
    assert code == EXIT_SUCCESS and table(out)[0]["path"].endswith("c.txt")
    code, _, err = cli("create", ["--temporary", f"{workdir}/missingdir"])
    assert code == EXIT_ERROR and "not a directory" in err
    code, _, err = cli("create")
    assert code == EXIT_ERROR and "no paths" in err
    code, _, err = cli("create", [f"{workdir}/missingdir/x.txt"])
    assert code == EXIT_ERROR and "no such directory" in err
    write(f"{workdir}/file.txt")
    code, _, err = cli("create", ["--directory", f"{workdir}/file.txt"])
    assert code == EXIT_ERROR and "create:" in err


def test_link(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt", "data")
    code, out, err = cli("link", [f"{workdir}/a.txt", f"{workdir}/hard.txt"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"path": f"{workdir}/hard.txt", "target": f"{workdir}/a.txt", "type": "hard"}
    ]
    code, out, _ = cli("link", ["--symbolic", f"{workdir}/a.txt", f"{workdir}/sym.txt"])
    assert code == EXIT_SUCCESS
    assert table(out)[0]["type"] == "symbolic"
    assert os.path.islink(f"{workdir}/sym.txt")
    code, _, err = cli("link", [f"{workdir}/a.txt", f"{workdir}/sym.txt"])
    assert code == EXIT_ERROR and "destination exists" in err
    code, _, err = cli(
        "link", ["--interactive", f"{workdir}/a.txt", f"{workdir}/sym.txt"], stdin="n\n"
    )
    assert code == EXIT_SUCCESS and "overwrite" in err
    code, out, _ = cli(
        "link", ["--interactive", f"{workdir}/a.txt", f"{workdir}/sym.txt"], stdin="y\n"
    )
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli("link", ["--force", f"{workdir}/a.txt", f"{workdir}/hard.txt"])
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    os.mkdir(f"{workdir}/dir")
    code, _, err = cli("link", ["--force", f"{workdir}/a.txt", f"{workdir}/dir"])
    assert code == EXIT_ERROR and "cannot overwrite directory" in err
    code, _, err = cli("link", [f"{workdir}/missing.txt", f"{workdir}/m.txt"])
    assert code == EXIT_ERROR and "link:" in err
    code, _, err = cli("link", [])
    assert code == EXIT_ERROR and "required" in err


def test_permit(cli, table, workdir) -> None:
    write(f"{workdir}/a.txt")
    code, out, err = cli("permit", [f"{workdir}/a.txt", "--mode", "600"])
    assert code == EXIT_SUCCESS and err == ""
    row = table(out)[0]
    assert row["mode"] == "-rw-------"
    assert stat.S_IMODE(os.stat(f"{workdir}/a.txt").st_mode) == 0o600
    os.mkdir(f"{workdir}/sub")
    write(f"{workdir}/sub/c.txt")
    code, out, _ = cli("permit", ["--recursive", "--mode", "700", workdir])
    assert code == EXIT_SUCCESS
    assert stat.S_IMODE(os.stat(workdir).st_mode) == 0o700
    assert stat.S_IMODE(os.stat(f"{workdir}/a.txt").st_mode) == 0o700
    assert stat.S_IMODE(os.stat(f"{workdir}/sub").st_mode) == 0o700
    assert stat.S_IMODE(os.stat(f"{workdir}/sub/c.txt").st_mode) == 0o700
    code, out, _ = cli("permit", ["--reverse", "--mode", "644", f"{workdir}/a.txt"])
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    code, out, _ = cli("permit", [f"{workdir}/a.txt", "--mode", "0o640"])
    assert code == EXIT_SUCCESS and table(out)[0]["mode"] == "-rw-r-----"
    code, out, _ = cli("permit", [f"{workdir}/a.txt", "--mode", "644"])
    assert code == EXIT_SUCCESS
    code, out, _ = cli("permit", ["--owner", "0", "--group", "0", f"{workdir}/a.txt"])
    assert code == EXIT_SUCCESS
    assert os.stat(f"{workdir}/a.txt").st_uid == 0
    assert os.stat(f"{workdir}/a.txt").st_gid == 0
    code, out, _ = cli(
        "permit", ["--owner", "999999", "--group", "999999", f"{workdir}/a.txt"]
    )
    assert code == EXIT_SUCCESS
    row = table(out)[0]
    assert row["owner"] == "999999"
    assert row["group"] == "999999"
    assert os.stat(f"{workdir}/a.txt").st_uid == 999999
    assert os.stat(f"{workdir}/a.txt").st_gid == 999999
    code, _, err = cli("permit", [f"{workdir}/a.txt"])
    assert code == EXIT_ERROR and "at least one" in err
    code, _, err = cli("permit", [f"{workdir}/a.txt", "--mode", "999"])
    assert code == EXIT_ERROR and "invalid mode" in err
    code, _, err = cli("permit", [f"{workdir}/a.txt", "--owner", "no-such-user"])
    assert code == EXIT_ERROR and "unknown user" in err
    code, _, err = cli("permit", [f"{workdir}/a.txt", "--group", "no-such-group"])
    assert code == EXIT_ERROR and "unknown group" in err
    code, _, err = cli("permit", [f"{workdir}/missing", "--mode", "600"])
    assert code == EXIT_ERROR and "no such path" in err
