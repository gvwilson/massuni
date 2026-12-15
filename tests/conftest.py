"""Shared pytest fixtures and CLI helpers for the massuni test suite."""

from __future__ import annotations

import contextlib
import importlib
import io
import itertools
import json
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any, Callable

import pytest
from pyfakefs.fake_filesystem import FakeFilesystem
from pyfakefs.fake_filesystem_unittest import Patcher

import massuni

PACKAGE_DIR = Path(massuni.__file__).resolve().parent

# Import every command module before pyfakefs starts patching imports so that
# test invocations can resolve them without reading from the real filesystem.
for _path in sorted(PACKAGE_DIR.glob("*.py")):
    if _path.stem in {"__init__", "utils"}:
        continue
    importlib.import_module(f"massuni.{_path.stem}")

_DIR_COUNTER = itertools.count()


class _TtyStringIO(io.StringIO):
    """A StringIO that claims to be a terminal."""

    def isatty(self) -> bool:
        return True


def parse_table(stdout: str) -> list[dict[str, Any]]:
    header, _, body = stdout.partition("\n")
    assert header == "#table", f"expected #table header, got {header!r}"
    result = json.loads(body)
    assert isinstance(result, list)
    return result


def parse_scalar(stdout: str) -> Any:
    header, _, body = stdout.partition("\n")
    assert header == "#scalar", f"expected #scalar header, got {header!r}"
    return json.loads(body)


def run_cli(
    name: str, args: Sequence[str] = (), stdin: str = "", tty: bool = False
) -> tuple[int, str, str]:
    module_name = "from_cmd" if name == "from" else name.replace("-", "_")
    module = sys.modules[f"massuni.{module_name}"]
    out: io.StringIO = _TtyStringIO() if tty else io.StringIO()
    err = io.StringIO()
    old_argv = sys.argv
    old_stdin = sys.stdin
    sys.argv = [name, *args]
    sys.stdin = io.StringIO(stdin)
    code = 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                module.main()
            except SystemExit as exc:
                value = exc.code
                if value is None:
                    code = 0
                elif isinstance(value, int):
                    code = value
                else:
                    code = 1
    finally:
        sys.argv = old_argv
        sys.stdin = old_stdin
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def fake_fs() -> Iterator[FakeFilesystem]:
    patcher = Patcher()
    patcher.setUp()
    try:
        fs = patcher.fs
        assert fs is not None
        fs.create_dir("/data/sub")
        fs.create_file("/data/notes.txt", contents="alpha\nbeta\ngamma\n")
        fs.create_file(
            "/data/sub/nested.txt", contents="needle one\nno match\nNeedle two\n"
        )
        fs.create_file(
            "/data/data.json",
            contents='{"items": [{"id": 1}, {"id": 2}], "total": 2}',
        )
        fs.create_file("/data/table.csv", contents="name,score\na,10\nb,20\n")
        fs.create_file("/data/empty.txt", contents="")
        fs.create_symlink("/data/notes-link", "/data/notes.txt")
        fs.add_real_directory(
            str(PACKAGE_DIR), read_only=True, target_path=str(PACKAGE_DIR)
        )
        yield fs
    finally:
        patcher.tearDown()


@pytest.fixture(scope="module")
def data_dir(fake_fs: FakeFilesystem) -> str:
    return "/data"


@pytest.fixture
def workdir(fake_fs: FakeFilesystem) -> str:
    path = f"/work-{next(_DIR_COUNTER)}"
    fake_fs.create_dir(path)
    return path


@pytest.fixture
def cli() -> Callable[..., tuple[int, str, str]]:
    return run_cli


@pytest.fixture
def table() -> Callable[[str], list[dict[str, Any]]]:
    return parse_table


@pytest.fixture
def scalar() -> Callable[[str], Any]:
    return parse_scalar
