"""Tests for system-oriented producer commands."""

from __future__ import annotations

import importlib
import socket
from types import SimpleNamespace
from typing import Any

import pytest

from massuni import utils
from massuni.utils import EXIT_ERROR, EXIT_SUCCESS

system_module = importlib.import_module("massuni.system")
user_module = importlib.import_module("massuni.user")
time_module = importlib.import_module("massuni.time")


def fake_proc(
    stdout: str = "", returncode: int = 0, stderr: str = ""
) -> SimpleNamespace:
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


def test_processes(monkeypatch, cli, table) -> None:
    ps_output = (
        "    1     0 root  0.5  0.1 /sbin/launchd\n"
        "   42     1 alice 10.0 2.5 python app.py --flag\n"
        "malformed line\n"
    )
    calls: list[list[str]] = []

    def fake_run(argv: list[str]) -> SimpleNamespace:
        calls.append(list(argv))
        return fake_proc(ps_output)

    monkeypatch.setattr(utils, "run_command", fake_run)
    code, out, err = cli("processes")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows[0] == {
        "pid": 1,
        "ppid": 0,
        "user": "root",
        "cpu": 0.5,
        "mem": 0.1,
        "command": "/sbin/launchd",
    }
    assert rows[1]["command"] == "python app.py --flag"
    code, out, _ = cli("processes", ["--reverse"])
    assert code == EXIT_SUCCESS and table(out)[0]["pid"] == 42
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=1, stderr="ps failed")
    )
    code, _, err = cli("processes")
    assert code == EXIT_ERROR and "ps failed" in err
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=1, stderr="")
    )
    code, _, err = cli("processes")
    assert code == EXIT_ERROR and "ps failed" in err


def test_space(monkeypatch, cli, table) -> None:
    df_output = (
        "Filesystem 1024-blocks Used Available Capacity Mounted on\n"
        "/dev/disk1 100 40 50 44% /mnt\n"
        "badline\n"
        "devfs 1 x 1 100% /dev\n"
    )
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=df_output))
    code, out, err = cli("space")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows == [
        {
            "filesystem": "/dev/disk1",
            "size": 102400,
            "used": 40960,
            "available": 51200,
            "mount": "/mnt",
        }
    ]
    code, out, _ = cli("space", ["--reverse", "/mnt"])
    assert code == EXIT_SUCCESS and len(table(out)) == 1
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=1, stderr="df failed")
    )
    code, _, err = cli("space")
    assert code == EXIT_ERROR and "df failed" in err


def test_system(monkeypatch, cli, table) -> None:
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
    code, out, err = cli("system")
    assert code == EXIT_SUCCESS and err == ""
    row = table(out)[0]
    assert row == {
        "os": "Darwin",
        "kernel": "24.0",
        "hostname": "host",
        "arch": "arm64",
        "uptime": 1000,
    }
    monkeypatch.setattr(system_module.platform, "system", lambda: "Other")
    code, out, _ = cli("system")
    assert code == EXIT_SUCCESS and table(out)[0]["uptime"] is None
    code, _, err = cli("system", ["--bogus"])
    assert code == EXIT_ERROR and "unrecognized arguments" in err


def test_user(monkeypatch, cli, table) -> None:
    monkeypatch.setattr(user_module.os, "getuid", lambda: 1000)
    monkeypatch.setattr(user_module.os, "getgroups", lambda: [100, 200, 300])
    monkeypatch.setattr(
        user_module.pwd,
        "getpwuid",
        lambda uid: SimpleNamespace(pw_name="alice", pw_uid=uid, pw_gid=100),
    )

    def get_group(gid: int) -> Any:
        if gid == 300:
            raise KeyError(gid)
        return SimpleNamespace(gr_name={100: "staff", 200: "devs"}[gid])

    monkeypatch.setattr(user_module.grp, "getgrgid", get_group)
    code, out, err = cli("user")
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {
            "name": "alice",
            "uid": 1000,
            "gid": 100,
            "groups": ["staff", "devs", "300"],
        }
    ]
    code, _, err = cli("user", ["--bogus"])
    assert code == EXIT_ERROR and "unrecognized arguments" in err


def test_time(monkeypatch, cli, table) -> None:
    monkeypatch.setattr(time_module.time, "time", lambda: 1700000000.0)
    code, out, err = cli("time")
    assert code == EXIT_SUCCESS and err == ""
    row = table(out)[0]
    assert row["epoch"] == 1700000000
    assert row["utc"].endswith("+00:00")
    assert "T" in row["now"]
    code, _, err = cli("time", ["--bogus"])
    assert code == EXIT_ERROR and "unrecognized arguments" in err


def test_environment(monkeypatch, cli, table) -> None:
    monkeypatch.setenv("JEFF_TEST_VARIABLE", "hello")
    code, out, err = cli("environment")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert {"name": "JEFF_TEST_VARIABLE", "value": "hello"} in rows
    code, out, _ = cli("environment", ["--reverse"])
    assert code == EXIT_SUCCESS and len(table(out)) >= 2
    code, _, err = cli("environment", ["--bogus"])
    assert code == EXIT_ERROR and "unrecognized arguments" in err


def test_interfaces_ifconfig(monkeypatch, cli, table) -> None:
    sample = (
        "lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384\n"
        "\tinet 127.0.0.1 netmask 0xff000000\n"
        "\tinet6 ::1 prefixlen 128\n"
        "en0: flags=8863<UP,BROADCAST,RUNNING,MULTICAST> mtu 1500\n"
        "\tether aa:bb:cc:dd:ee:ff\n"
        "\tinet 192.168.1.2 netmask 0xffffff00\n"
        "\tstatus: inactive\n"
        "gif0: flags=8010<POINTOPOINT,MULTICAST> mtu 1280\n"
    )
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=sample))
    code, out, err = cli("interfaces")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert [row["name"] for row in rows] == ["lo0", "lo0", "en0", "gif0"]
    assert rows[0] == {
        "name": "lo0",
        "address": "127.0.0.1",
        "mac": None,
        "state": "up",
    }
    assert rows[2]["mac"] == "aa:bb:cc:dd:ee:ff"
    assert rows[2]["state"] == "inactive"
    assert rows[3]["address"] is None
    code, out, _ = cli("interfaces", ["--reverse"])
    assert code == EXIT_SUCCESS and table(out)[0]["name"] == "gif0"


def test_interfaces_ip_fallback_and_error(monkeypatch, cli, table) -> None:
    ip_sample = (
        "2: eth0    inet 10.0.0.5/24 brd 10.0.0.255 scope global eth0 link/ether aa:bb:cc:dd:ee:ff\n"
        "2: eth0    inet6 fe80::1/64 scope link\n"
        "3: lo    inet 127.0.0.1/8 scope host lo\n"
    )

    def fake_run(argv: list[str]) -> SimpleNamespace:
        if argv[0] == "ifconfig":
            raise utils.ToolError("missing ifconfig")
        assert argv[0] == "ip"
        return fake_proc(stdout=ip_sample)

    monkeypatch.setattr(utils, "run_command", fake_run)
    code, out, err = cli("interfaces")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert [row["name"] for row in rows] == ["eth0", "eth0", "lo"]
    assert rows[0]["mac"] == "aa:bb:cc:dd:ee:ff"
    assert rows[1]["address"] == "fe80::1"

    def fail_run(argv: list[str]) -> SimpleNamespace:
        if argv[0] == "ifconfig":
            raise utils.ToolError("missing ifconfig")
        return fake_proc(returncode=1, stderr="ip failed")

    monkeypatch.setattr(utils, "run_command", fail_run)
    code, _, err = cli("interfaces")
    assert code == EXIT_ERROR and "ip failed" in err


def test_connections_netstat(monkeypatch, cli, table) -> None:
    sample = (
        "Active Internet connections (including servers)\n"
        "Proto Recv-Q Send-Q  Local Address   Foreign Address  (state)\n"
        "tcp4  0  0  127.0.0.1.80  10.0.0.1.443  ESTABLISHED\n"
        "udp4  0  0  *.5353  *.*\n"
        "Active LOCAL (UNIX) domain sockets\n"
        "short line\n"
    )
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=sample))
    code, out, err = cli("connections")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows == [
        {
            "protocol": "tcp4",
            "local": "127.0.0.1.80",
            "remote": "10.0.0.1.443",
            "state": "ESTABLISHED",
        },
        {
            "protocol": "udp4",
            "local": "*.5353",
            "remote": "*.*",
            "state": "",
        },
    ]
    code, out, _ = cli("connections", ["--reverse"])
    assert code == EXIT_SUCCESS and table(out)[0]["protocol"] == "udp4"


def test_connections_ss_fallback_and_error(monkeypatch, cli, table) -> None:
    ss_sample = (
        "Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port Process\n"
        "tcp LISTEN 0 128 127.0.0.1:80 0.0.0.0:*\n"
        "bad line\n"
    )

    def fake_run(argv: list[str]) -> SimpleNamespace:
        if argv[0] == "netstat":
            raise utils.ToolError("missing netstat")
        assert argv[0] == "ss"
        return fake_proc(stdout=ss_sample)

    monkeypatch.setattr(utils, "run_command", fake_run)
    code, out, err = cli("connections")
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {
            "protocol": "tcp",
            "local": "127.0.0.1:80",
            "remote": "0.0.0.0:*",
            "state": "LISTEN",
        }
    ]

    def fail_run(argv: list[str]) -> SimpleNamespace:
        if argv[0] == "netstat":
            raise utils.ToolError("missing netstat")
        return fake_proc(returncode=1, stderr="ss failed")

    monkeypatch.setattr(utils, "run_command", fail_run)
    code, _, err = cli("connections")
    assert code == EXIT_ERROR and "ss failed" in err


def test_mounts(monkeypatch, cli, table) -> None:
    sample = (
        "/dev/disk3s1 on / (apfs, sealed, local, read-only, journaled)\n"
        "/dev/sda1 on /home type ext4 (rw,relatime)\n"
        "noise line\n"
    )
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=sample))
    code, out, err = cli("mounts")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows[0] == {
        "device": "/dev/disk3s1",
        "mountpoint": "/",
        "fstype": "apfs",
        "options": "sealed,local,read-only,journaled",
    }
    assert rows[1] == {
        "device": "/dev/sda1",
        "mountpoint": "/home",
        "fstype": "ext4",
        "options": "rw,relatime",
    }
    code, out, _ = cli("mounts", ["--reverse"])
    assert code == EXIT_SUCCESS and table(out)[0]["fstype"] == "ext4"
    monkeypatch.setattr(
        utils,
        "run_command",
        lambda argv: fake_proc(returncode=1, stderr="mount failed"),
    )
    code, _, err = cli("mounts")
    assert code == EXIT_ERROR and "mount failed" in err


def test_logged_in(monkeypatch, cli, table) -> None:
    sample = (
        "alice pts/0 2026-12-15 09:00 (10.0.0.2)\nbob console Dec 10 15:16\nshort\n"
    )
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=sample))
    code, out, err = cli("logged-in")
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows[0]["user"] == "alice"
    assert rows[0]["tty"] == "pts/0"
    assert rows[0]["host"] == "10.0.0.2"
    assert rows[0]["since"].startswith("2026-12-15T09:00:00")
    assert rows[1]["user"] == "bob"
    assert rows[1]["host"] is None
    assert "T15:16:00" in rows[1]["since"]
    code, out, _ = cli("logged-in", ["--reverse"])
    assert code == EXIT_SUCCESS and table(out)[0]["user"] == "bob"
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=1, stderr="who failed")
    )
    code, _, err = cli("logged-in")
    assert code == EXIT_ERROR and "who failed" in err
