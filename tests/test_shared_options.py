"""Tests that every parser-based tool exercises its shared CLI options."""

from __future__ import annotations

import gzip
import importlib
import json
import os
import socket
import tomllib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import massuni
from massuni import utils
from massuni.utils import EXIT_FAILURE, EXIT_SUCCESS

PACKAGE_DIR = Path(massuni.__file__).resolve().parent
HAND_PARSED = {"to", "from", "test"}
with open(PACKAGE_DIR.parent / "pyproject.toml", "rb") as _handle:
    PARSER_TOOLS = sorted(
        name
        for name in tomllib.load(_handle)["project"]["scripts"]
        if name not in HAND_PARSED
    )

SHARED_FLAGS = [
    "--recursive",
    "--ignore-case",
    "--reverse",
    "--human",
    "--quiet",
    "--force",
    "--interactive",
]

fetch_module = importlib.import_module("massuni.fetch")
connect_module = importlib.import_module("massuni.connect")
send_module = importlib.import_module("massuni.send")
lookup_module = importlib.import_module("massuni.lookup")
run_module = importlib.import_module("massuni.run")
signal_module = importlib.import_module("massuni.signal")
system_module = importlib.import_module("massuni.system")
user_module = importlib.import_module("massuni.user")
time_module = importlib.import_module("massuni.time")
which_module = importlib.import_module("massuni.which")

TABLE = '#table\n[{"a":1,"n":2,"name":"x"},{"a":2,"n":4,"name":"y"}]\n'
PS_OUTPUT = (
    "    1     0 root  0.5  0.1 /sbin/launchd\n"
    "   42     1 alice 10.0 2.5 python app.py --flag\n"
    "malformed line\n"
)
DF_OUTPUT = (
    "Filesystem 1024-blocks Used Available Capacity Mounted on\n"
    "/dev/disk1 100 40 50 44% /mnt\n"
    "badline\n"
)
IFCONFIG_OUTPUT = (
    "lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384\n"
    "\tinet 127.0.0.1 netmask 0xff000000\n"
    "en0: flags=8863<UP,BROADCAST,RUNNING,MULTICAST> mtu 1500\n"
    "\tether aa:bb:cc:dd:ee:ff\n"
    "\tinet 192.168.1.2 netmask 0xffffff00\n"
)
NETSTAT_OUTPUT = (
    "Proto Recv-Q Send-Q  Local Address   Foreign Address  (state)\n"
    "tcp4  0  0  127.0.0.1.80  10.0.0.1.443  ESTABLISHED\n"
    "udp4  0  0  *.5353  *.*\n"
)
MOUNT_OUTPUT = (
    "/dev/disk3s1 on / (apfs, sealed, local, read-only, journaled)\n"
    "/dev/sda1 on /home type ext4 (rw,relatime)\n"
)
WHO_OUTPUT = "alice pts/0 2026-12-15 09:00 (10.0.0.2)\nbob console Dec 10 15:16\n"
PING_OUTPUT = (
    "PING 127.0.0.1: 56 data bytes\n"
    "64 bytes from 127.0.0.1: time=0.123 ms\n"
    "64 bytes from 127.0.0.1: time=0.100 ms\n"
)
TRACE_OUTPUT = (
    "traceroute to example.com (93.184.216.34), 30 hops max, 60 byte packets\n"
    " 1  gateway (192.168.1.1)  1.234 ms  1.100 ms  1.000 ms\n"
    " 2  * * *\n"
)
PROCESS_ROWS = [
    {
        "pid": 10,
        "ppid": 1,
        "user": "alice",
        "cpu": 1.0,
        "mem": 0.5,
        "command": "/usr/bin/python app.py --flag",
    },
    {
        "pid": 20,
        "ppid": 1,
        "user": "bob",
        "cpu": 9.0,
        "mem": 2.0,
        "command": "/sbin/helper",
    },
]


def fake_proc(
    stdout: str = "", returncode: int = 0, stderr: str = ""
) -> SimpleNamespace:
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class FakeResponse:
    status = 200
    headers = {"Content-Type": "text/plain; charset=utf-8"}

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def geturl(self) -> str:
        return "https://example.com/final"

    def read(self) -> bytes:
        return b"hello"


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def write_bytes(path: str, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)


def scenario(
    tool: str, directory: str, monkeypatch: pytest.MonkeyPatch
) -> tuple[list[str], str, int]:
    """Prepare a minimal valid invocation for tool inside directory."""
    if tool == "archive":
        src = os.path.join(directory, "a.txt")
        write_text(src, "hello")
        archive = os.path.join(directory, "out.tar")
        return ["--create", "--file", archive, src], "", EXIT_SUCCESS
    if tool == "calc":
        return ["1 + 1"], "", EXIT_SUCCESS
    if tool == "checksum":
        path = os.path.join(directory, "data.txt")
        write_text(path, "hello")
        return [path], "", EXIT_SUCCESS
    if tool == "compress":
        path = os.path.join(directory, "a.txt")
        write_text(path, "hello")
        return [path], "", EXIT_SUCCESS
    if tool == "connect":
        monkeypatch.setattr(connect_module.os, "execvp", lambda program, argv: None)
        return ["example.com"], "", EXIT_SUCCESS
    if tool == "connections":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=NETSTAT_OUTPUT)
        )
        return [], "", EXIT_SUCCESS
    if tool == "copy":
        src = os.path.join(directory, "a.txt")
        write_text(src, "hello")
        return [src, os.path.join(directory, "b.txt")], "", EXIT_SUCCESS
    if tool == "count":
        return [], TABLE, EXIT_SUCCESS
    if tool == "create":
        return [os.path.join(directory, "new.txt")], "", EXIT_SUCCESS
    if tool == "echo":
        return ["hi"], "", EXIT_SUCCESS
    if tool == "environment":
        return [], "", EXIT_SUCCESS
    if tool == "expand":
        path = os.path.join(directory, "a.gz")
        write_bytes(path, gzip.compress(b"hello"))
        return [path], "", EXIT_SUCCESS
    if tool == "expr":
        return ["1 < 2"], "", EXIT_SUCCESS
    if tool == "false":
        return [], "", EXIT_FAILURE
    if tool == "fetch":

        def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
            return FakeResponse()

        monkeypatch.setattr(fetch_module.urllib.request, "urlopen", fake_urlopen)
        return ["https://example.com"], "", EXIT_SUCCESS
    if tool == "filter":
        return ["a > 0"], TABLE, EXIT_SUCCESS
    if tool == "find":
        write_text(os.path.join(directory, "file.txt"), "x")
        return [directory], "", EXIT_SUCCESS
    if tool == "flatten":
        return [], TABLE, EXIT_SUCCESS
    if tool == "from-csv":
        return [], "a,b\n1,2\n", EXIT_SUCCESS
    if tool == "from-json":
        return [], '[{"a": 1}]', EXIT_SUCCESS
    if tool == "go":
        return [directory], "", EXIT_SUCCESS
    if tool == "group":
        return ["name"], TABLE, EXIT_SUCCESS
    if tool == "head":
        return ["1"], TABLE, EXIT_SUCCESS
    if tool == "help":
        return [], "", EXIT_SUCCESS
    if tool == "interfaces":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=IFCONFIG_OUTPUT)
        )
        return [], "", EXIT_SUCCESS
    if tool == "join":
        right = os.path.join(directory, "right.json")
        write_text(right, json.dumps([{"id": 1, "score": 9}]))
        return [right, "--on", "id"], '#table\n[{"id":1,"name":"x"}]\n', EXIT_SUCCESS
    if tool == "link":
        src = os.path.join(directory, "a.txt")
        write_text(src, "data")
        return [src, os.path.join(directory, "hard.txt")], "", EXIT_SUCCESS
    if tool == "list":
        write_text(os.path.join(directory, "file.txt"), "x")
        return [directory], "", EXIT_SUCCESS
    if tool == "logged-in":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=WHO_OUTPUT)
        )
        return [], "", EXIT_SUCCESS
    if tool == "lookup":

        def fake_getaddrinfo(
            name: str, port: Any, family: int, socktype: int
        ) -> list[Any]:
            if family == socket.AF_INET:
                return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.2.3.4", 0))]
            return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", 0, 0, 0))]

        monkeypatch.setattr(lookup_module.socket, "getaddrinfo", fake_getaddrinfo)
        return ["example.com"], "", EXIT_SUCCESS
    if tool == "map":
        return ["double = n * 2"], TABLE, EXIT_SUCCESS
    if tool in ("max", "mean", "min", "sum"):
        return ["n"], TABLE, EXIT_SUCCESS
    if tool == "monitor":
        monkeypatch.setattr(
            utils, "process_rows", lambda: [dict(row) for row in PROCESS_ROWS]
        )
        return [], "", EXIT_SUCCESS
    if tool == "mounts":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=MOUNT_OUTPUT)
        )
        return [], "", EXIT_SUCCESS
    if tool == "move":
        src = os.path.join(directory, "a.txt")
        write_text(src, "hello")
        return [src, os.path.join(directory, "b.txt")], "", EXIT_SUCCESS
    if tool == "permit":
        path = os.path.join(directory, "a.txt")
        write_text(path, "hello")
        return [path, "--mode", "600"], "", EXIT_SUCCESS
    if tool == "processes":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=PS_OUTPUT)
        )
        return [], "", EXIT_SUCCESS
    if tool == "reach":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=PING_OUTPUT)
        )
        return ["--count", "2", "127.0.0.1"], "", EXIT_SUCCESS
    if tool == "read":
        path = os.path.join(directory, "lines.txt")
        write_text(path, "one\ntwo\n")
        return [path], "", EXIT_SUCCESS
    if tool == "remove":
        path = os.path.join(directory, "gone.txt")
        write_text(path, "bye")
        return [path], "", EXIT_SUCCESS
    if tool == "replace":
        return ["x", "y"], '#table\n[{"a":"x1"},{"a":"x2"}]\n', EXIT_SUCCESS
    if tool == "resolve":
        path = os.path.join(directory, "real.txt")
        write_text(path, "x")
        return [path], "", EXIT_SUCCESS
    if tool == "run":
        monkeypatch.setattr(
            run_module.subprocess,
            "run",
            lambda command, **kwargs: SimpleNamespace(returncode=0),
        )
        return ["echo", "hi"], "", EXIT_SUCCESS
    if tool == "schema":
        return [], TABLE, EXIT_SUCCESS
    if tool == "search":
        path = os.path.join(directory, "match.txt")
        write_text(path, "needle here\n")
        return ["needle", path], "", EXIT_SUCCESS
    if tool == "select":
        return ["a"], TABLE, EXIT_SUCCESS
    if tool == "send":
        monkeypatch.setattr(
            send_module.subprocess,
            "run",
            lambda argv: SimpleNamespace(returncode=0),
        )
        return ["a.txt", "host:dest"], "", EXIT_SUCCESS
    if tool == "seq":
        return ["2"], "", EXIT_SUCCESS
    if tool == "signal":
        monkeypatch.setattr(signal_module.os, "kill", lambda pid, number: None)
        return ["1234"], "", EXIT_SUCCESS
    if tool == "sleep":
        return ["0"], "", EXIT_SUCCESS
    if tool == "sort":
        return ["a"], TABLE, EXIT_SUCCESS
    if tool == "space":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=DF_OUTPUT)
        )
        return [], "", EXIT_SUCCESS
    if tool == "system":
        monkeypatch.setattr(system_module.platform, "system", lambda: "Darwin")
        monkeypatch.setattr(system_module.platform, "release", lambda: "24.0")
        monkeypatch.setattr(system_module.platform, "machine", lambda: "arm64")
        monkeypatch.setattr(system_module.socket, "gethostname", lambda: "host")
        monkeypatch.setattr(system_module.time, "time", lambda: 2000.0)
        monkeypatch.setattr(
            utils,
            "run_command",
            lambda argv: fake_proc(stdout="{ sec = 1000, usec = 0 }"),
        )
        return [], "", EXIT_SUCCESS
    if tool == "tail":
        return ["1"], TABLE, EXIT_SUCCESS
    if tool == "time":
        monkeypatch.setattr(time_module.time, "time", lambda: 1700000000.0)
        return [], "", EXIT_SUCCESS
    if tool == "to-csv":
        return [], TABLE, EXIT_SUCCESS
    if tool == "to-json":
        return [], TABLE, EXIT_SUCCESS
    if tool == "to-plain":
        return [], '#table\n[{"name":"a"},{"name":"b"}]\n', EXIT_SUCCESS
    if tool == "to-table":
        return [], TABLE, EXIT_SUCCESS
    if tool == "trace":
        monkeypatch.setattr(
            utils, "run_command", lambda argv: fake_proc(stdout=TRACE_OUTPUT)
        )
        return ["example.com"], "", EXIT_SUCCESS
    if tool == "true":
        return [], "", EXIT_SUCCESS
    if tool == "unique":
        return ["a"], TABLE, EXIT_SUCCESS
    if tool == "usage":
        path = os.path.join(directory, "data.txt")
        write_text(path, "hello")
        return [path], "", EXIT_SUCCESS
    if tool == "user":
        monkeypatch.setattr(user_module.os, "getuid", lambda: 1000)
        monkeypatch.setattr(user_module.os, "getgroups", lambda: [100, 200])
        monkeypatch.setattr(
            user_module.pwd,
            "getpwuid",
            lambda uid: SimpleNamespace(pw_name="alice", pw_uid=uid, pw_gid=100),
        )
        monkeypatch.setattr(
            user_module.grp,
            "getgrgid",
            lambda gid: SimpleNamespace(
                gr_name={100: "staff", 200: "devs"}.get(gid, str(gid))
            ),
        )
        return [], "", EXIT_SUCCESS
    if tool == "which":
        monkeypatch.setattr(which_module.shutil, "which", lambda name: f"/bin/{name}")
        return ["python"], "", EXIT_SUCCESS
    raise AssertionError(f"no scenario for {tool}")


@pytest.mark.parametrize("tool", PARSER_TOOLS)
def test_shared_options_exercised(
    tool: str, cli, workdir: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, out, err = cli(tool, ["--help"])
    assert code == EXIT_SUCCESS and "usage:" in out.lower(), (tool, code, err)
    code, short_out, err = cli(tool, ["-h"])
    assert code == EXIT_SUCCESS and short_out == out, (tool, code, err)
    code, out, err = cli(tool, ["--version"])
    assert (
        code == EXIT_SUCCESS
        and out.startswith(f"{tool} ")
        and massuni.__version__ in out
    ), (
        tool,
        code,
        out,
        err,
    )

    base_dir = os.path.join(workdir, "base")
    os.makedirs(base_dir)
    args, stdin, expected = scenario(tool, base_dir, monkeypatch)
    code, base_out, err = cli(tool, args, stdin=stdin)
    assert code == expected, (tool, "baseline", code, err)

    for flag in SHARED_FLAGS:
        flag_dir = os.path.join(workdir, flag.lstrip("-"))
        os.makedirs(flag_dir)
        args, stdin, expected = scenario(tool, flag_dir, monkeypatch)
        code, out, err = cli(tool, [flag, *args], stdin=stdin)
        assert "unrecognized arguments" not in err, (tool, flag, err)
        assert code == expected, (tool, flag, code, err)
        if flag == "--quiet" and base_out:
            assert out == "", (tool, flag, out)


def test_reverse_reverses_rows_in_uncovered_tools(cli, table, workdir: str) -> None:
    code, out, _ = cli(
        "flatten",
        ["--reverse", "tags"],
        stdin='#table\n[{"name":"x","tags":["a","b"]}]\n',
    )
    assert code == EXIT_SUCCESS and [row["tags"] for row in table(out)] == ["b", "a"]

    rows = [{"name": "a", "n": 1}, {"name": "b", "n": 2}]
    code, out, _ = cli(
        "select", ["--reverse", "name"], stdin="#table\n" + json.dumps(rows) + "\n"
    )
    assert code == EXIT_SUCCESS and [row["name"] for row in table(out)] == ["b", "a"]

    code, out, _ = cli(
        "replace",
        ["--reverse", "1", "9"],
        stdin='#table\n[{"a":"1"},{"a":"2"}]\n',
    )
    assert code == EXIT_SUCCESS and [row["a"] for row in table(out)] == ["2", "9"]

    dest = os.path.join(workdir, "dest")
    os.mkdir(dest)
    write_text(os.path.join(workdir, "a.txt"), "a")
    write_text(os.path.join(workdir, "b.txt"), "b")
    code, out, _ = cli(
        "move",
        [
            "--reverse",
            os.path.join(workdir, "a.txt"),
            os.path.join(workdir, "b.txt"),
            dest,
        ],
    )
    assert code == EXIT_SUCCESS and [row["path"] for row in table(out)] == [
        os.path.join(dest, "b.txt"),
        os.path.join(dest, "a.txt"),
    ]


def test_list_human_renders_bytes_on_tty(cli, workdir: str) -> None:
    write_bytes(os.path.join(workdir, "data.bin"), b"x" * 2048)
    code, out, err = cli("list", ["--human", workdir], tty=True)
    assert code == EXIT_SUCCESS and err == ""
    assert "2.0K" in out
