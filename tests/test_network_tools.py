"""Tests for network-related commands."""

from __future__ import annotations

import importlib
import io
import socket
import urllib.error
from email.message import Message
from types import SimpleNamespace
from typing import Any

import pytest

from massuni import utils
from massuni.utils import EXIT_ERROR, EXIT_FAILURE, EXIT_SUCCESS

fetch_module = importlib.import_module("massuni.fetch")
connect_module = importlib.import_module("massuni.connect")
send_module = importlib.import_module("massuni.send")
lookup_module = importlib.import_module("massuni.lookup")


def fake_proc(
    stdout: str = "", returncode: int = 0, stderr: str = ""
) -> SimpleNamespace:
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class FakeResponse:
    def __init__(
        self,
        body: bytes = b"hello",
        status: int = 200,
        url: str = "https://example.com/final",
        headers: dict[str, str] | None = None,
    ) -> None:
        self._body = body
        self.status = status
        self._url = url
        self.headers = headers or {"Content-Type": "text/plain; charset=utf-8"}

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def geturl(self) -> str:
        return self._url

    def read(self) -> bytes:
        return self._body


def test_fetch_default_and_metadata(monkeypatch, cli, scalar, table, workdir) -> None:
    requests: list[tuple[Any, float]] = []

    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        requests.append((request, timeout))
        return FakeResponse()

    monkeypatch.setattr(fetch_module.urllib.request, "urlopen", fake_urlopen)
    code, out, err = cli("fetch", ["https://example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert scalar(out) == "hello"
    assert requests[0][1] == 30.0
    code, out, _ = cli(
        "fetch",
        [
            "--method",
            "POST",
            "--header",
            "X-Test: value",
            "--data",
            "body",
            "--timeout",
            "5",
            "--metadata",
            "https://example.com",
        ],
    )
    assert code == EXIT_SUCCESS
    assert table(out) == [
        {
            "url": "https://example.com/final",
            "status": 200,
            "content_type": "text/plain; charset=utf-8",
            "size": 5,
            "path": None,
        }
    ]
    request = requests[-1][0]
    assert request.get_method() == "POST"
    assert request.get_header("X-test") == "value"
    assert request.data == b"body"
    assert requests[-1][1] == 5.0
    output_path = f"{workdir}/out.txt"
    code, out, _ = cli("fetch", ["--output", output_path, "https://example.com"])
    assert code == EXIT_SUCCESS and scalar(out) == output_path
    with open(output_path, "rb") as handle:
        assert handle.read() == b"hello"
    code, _, err = cli("fetch", ["--output", output_path, "https://example.com"])
    assert code == EXIT_ERROR and "destination exists" in err
    code, out, _ = cli(
        "fetch",
        ["--force", "--metadata", "--output", output_path, "https://example.com"],
    )
    assert code == EXIT_SUCCESS and table(out)[0]["path"] == output_path
    code, _, err = cli(
        "fetch",
        ["--interactive", "--output", output_path, "https://example.com"],
        stdin="n\n",
    )
    assert code == EXIT_SUCCESS and "overwrite" in err


def test_fetch_errors(monkeypatch, cli, table) -> None:
    def raise_http(request: Any, timeout: float) -> FakeResponse:
        headers = Message()
        headers["Content-Type"] = "text/html"
        raise urllib.error.HTTPError(
            "https://example.com", 404, "Not Found", headers, io.BytesIO(b"missing")
        )

    monkeypatch.setattr(fetch_module.urllib.request, "urlopen", raise_http)
    code, out, _ = cli("fetch", ["https://example.com"])
    assert code == EXIT_SUCCESS and out == '#scalar\n"missing"\n'
    code, out, _ = cli("fetch", ["--metadata", "https://example.com"])
    assert code == EXIT_SUCCESS and table(out)[0]["status"] == 404

    def raise_url(request: Any, timeout: float) -> FakeResponse:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(fetch_module.urllib.request, "urlopen", raise_url)
    code, _, err = cli("fetch", ["https://example.com"])
    assert code == EXIT_ERROR and "fetch failed" in err
    code, _, err = cli("fetch", ["--header", "bad", "https://example.com"])
    assert code == EXIT_ERROR and "invalid header" in err
    code, _, err = cli("fetch", ["--timeout", "0", "https://example.com"])
    assert code == EXIT_ERROR and "positive" in err
    code, _, err = cli("fetch", [])
    assert code == EXIT_ERROR and "missing URL" in err


def test_fetch_null_or_opaque_headers(monkeypatch, cli, table) -> None:
    def no_headers(request: Any, timeout: float) -> FakeResponse:
        response = FakeResponse()
        setattr(response, "headers", None)
        return response

    monkeypatch.setattr(fetch_module.urllib.request, "urlopen", no_headers)
    code, out, err = cli("fetch", ["--metadata", "https://example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out)[0]["content_type"] == ""

    def opaque_headers(request: Any, timeout: float) -> FakeResponse:
        response = FakeResponse()
        setattr(response, "headers", object())
        return response

    monkeypatch.setattr(fetch_module.urllib.request, "urlopen", opaque_headers)
    code, out, err = cli("fetch", ["--metadata", "https://example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out)[0]["content_type"] == ""


def test_connect(monkeypatch, cli) -> None:
    calls: list[list[str]] = []

    def fake_execvp(program: str, argv: list[str]) -> None:
        calls.append([program, *argv])

    monkeypatch.setattr(connect_module.os, "execvp", fake_execvp)
    code, _, err = cli("connect", ["example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert calls[-1] == ["ssh", "ssh", "example.com"]
    code, _, _ = cli(
        "connect",
        [
            "--user",
            "alice",
            "--port",
            "2222",
            "--identity",
            "key",
            "example.com",
            "--",
            "ls",
            "-l",
        ],
    )
    assert code == EXIT_SUCCESS
    assert calls[-1] == [
        "ssh",
        "ssh",
        "-l",
        "alice",
        "-p",
        "2222",
        "-i",
        "key",
        "example.com",
        "ls",
        "-l",
    ]
    code, _, err = cli("connect", ["example.com", "--", "--", "ls"])
    assert code == EXIT_SUCCESS and err == ""
    assert calls[-1] == ["ssh", "ssh", "example.com", "ls"]

    def missing(program: str, argv: list[str]) -> None:
        raise FileNotFoundError("ssh")

    monkeypatch.setattr(connect_module.os, "execvp", missing)
    code, _, err = cli("connect", ["example.com"])
    assert code == EXIT_ERROR and "required command not found: ssh" in err


def test_send(monkeypatch, cli) -> None:
    calls: list[list[str]] = []

    def fake_run(argv: list[str]) -> SimpleNamespace:
        calls.append(list(argv))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(send_module.subprocess, "run", fake_run)
    code, _, err = cli("send", ["a.txt", "host:dest"])
    assert code == EXIT_SUCCESS and err == ""
    assert calls[-1] == ["scp", "a.txt", "host:dest"]
    code, _, _ = cli(
        "send",
        [
            "--user",
            "alice",
            "--port",
            "2200",
            "--identity",
            "key",
            "--recursive",
            "dir",
            "host:dest",
        ],
    )
    assert code == EXIT_SUCCESS
    assert calls[-1] == [
        "scp",
        "-r",
        "-P",
        "2200",
        "-i",
        "key",
        "dir",
        "alice@host:dest",
    ]
    monkeypatch.setattr(
        send_module.subprocess, "run", lambda argv: SimpleNamespace(returncode=5)
    )
    code, _, _ = cli("send", ["a", "host:b"])
    assert code == 5

    def missing(argv: list[str]) -> SimpleNamespace:
        raise FileNotFoundError("scp")

    monkeypatch.setattr(send_module.subprocess, "run", missing)
    code, _, err = cli("send", ["a", "host:b"])
    assert code == EXIT_ERROR and "required command not found: scp" in err
    code, _, err = cli("send", ["only-one"])
    assert code == EXIT_ERROR and "usage" in err


def test_reach(monkeypatch, cli, table) -> None:
    commands: list[list[str]] = []
    ping_output = (
        "PING 127.0.0.1: 56 data bytes\n"
        "64 bytes from 127.0.0.1: time=0.123 ms\n"
        "64 bytes from 127.0.0.1: time=0.100 ms\n"
    )

    def fake_run(argv: list[str]) -> SimpleNamespace:
        commands.append(list(argv))
        return fake_proc(stdout=ping_output)

    monkeypatch.setattr(utils, "run_command", fake_run)
    code, out, err = cli("reach", ["--count", "2", "127.0.0.1"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"host": "127.0.0.1", "reachable": True, "latency": 0.1}]
    assert commands[-1] == ["ping", "-c", "2", "127.0.0.1"]
    monkeypatch.setattr(
        utils,
        "run_command",
        lambda argv: fake_proc(returncode=1, stdout="PING failed"),
    )
    code, out, _ = cli("reach", ["unreachable"])
    assert code == EXIT_FAILURE
    assert table(out)[0]["reachable"] is False
    assert table(out)[0]["latency"] is None
    code, _, err = cli("reach", ["--count", "0", "host"])
    assert code == EXIT_ERROR and "at least 1" in err


def test_trace(monkeypatch, cli, table) -> None:
    sample = (
        "traceroute to example.com (93.184.216.34), 30 hops max, 60 byte packets\n"
        " 1  gateway (192.168.1.1)  1.234 ms  1.100 ms  1.000 ms\n"
        " 2  * * *\n"
        " 3  10.0.0.1  2.500 ms  2.400 ms  2.300 ms\n"
        "noise\n"
    )
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=sample))
    code, out, err = cli("trace", ["example.com"])
    assert code == EXIT_SUCCESS and err == ""
    rows = table(out)
    assert rows[0] == {
        "hop": 1,
        "host": "gateway",
        "address": "192.168.1.1",
        "times": [1.234, 1.1, 1.0],
    }
    assert rows[1] == {"hop": 2, "host": None, "address": None, "times": []}
    assert rows[2]["hop"] == 3
    assert rows[2]["host"] == "10.0.0.1"
    assert rows[2]["address"] == "10.0.0.1"
    code, out, _ = cli("trace", ["--reverse", "example.com"])
    assert code == EXIT_SUCCESS and table(out)[0]["hop"] == 3
    monkeypatch.setattr(
        utils,
        "run_command",
        lambda argv: fake_proc(returncode=1, stderr="traceroute failed"),
    )
    code, _, err = cli("trace", ["example.com"])
    assert code == EXIT_ERROR and "traceroute failed" in err
    monkeypatch.setattr(
        utils,
        "run_command",
        lambda argv: fake_proc(stdout="header only\n"),
    )
    code, out, _ = cli("trace", ["example.com"])
    assert code == EXIT_FAILURE and table(out) == []


def test_trace_hostname_without_address(monkeypatch, cli, table) -> None:
    sample = " 1  router.example  1.500 ms\n"
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=sample))
    code, out, err = cli("trace", ["example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {
            "hop": 1,
            "host": "router.example",
            "address": None,
            "times": [1.5],
        }
    ]


def test_lookup_socket(monkeypatch, cli, table) -> None:
    def fake_getaddrinfo(name: str, port: Any, family: int, socktype: int) -> list[Any]:
        if family == socket.AF_INET:
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.2.3.4", 0)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.2.3.4", 0)),
            ]
        return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", 0, 0, 0))]

    monkeypatch.setattr(lookup_module.socket, "getaddrinfo", fake_getaddrinfo)
    code, out, err = cli("lookup", ["example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"name": "example.com", "type": "A", "value": "1.2.3.4"},
        {"name": "example.com", "type": "AAAA", "value": "::1"},
    ]
    code, out, _ = cli("lookup", ["--type", "a", "example.com"])
    assert code == EXIT_SUCCESS and table(out) == [
        {"name": "example.com", "type": "A", "value": "1.2.3.4"}
    ]
    code, out, _ = cli("lookup", ["--type", "AAAA", "--reverse", "example.com"])
    assert code == EXIT_SUCCESS and len(table(out)) == 1

    def failing(name: str, port: Any, family: int, socktype: int) -> list[Any]:
        raise socket.gaierror("not found")

    monkeypatch.setattr(lookup_module.socket, "getaddrinfo", failing)
    code, _, err = cli("lookup", ["missing.invalid"])
    assert code == EXIT_ERROR and "not found" in err


def test_lookup_external_tools(monkeypatch, cli, table) -> None:
    monkeypatch.setattr(
        lookup_module.shutil,
        "which",
        lambda name: "/usr/bin/dig" if name == "dig" else None,
    )
    monkeypatch.setattr(
        utils,
        "run_command",
        lambda argv: fake_proc(stdout='"v=spf1 -all"\n'),
    )
    code, out, err = cli("lookup", ["--type", "TXT", "example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"name": "example.com", "type": "TXT", "value": "v=spf1 -all"}
    ]
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(stdout="plain text\n")
    )
    code, out, err = cli("lookup", ["--type", "TXT", "example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"name": "example.com", "type": "TXT", "value": "plain text"}]
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=1, stderr="dig failed")
    )
    code, _, err = cli("lookup", ["--type", "MX", "example.com"])
    assert code == EXIT_ERROR and "dig failed" in err

    monkeypatch.setattr(
        lookup_module.shutil,
        "which",
        lambda name: "/usr/bin/host" if name == "host" else None,
    )
    host_output = (
        "example.com mail is handled by 10 mx.example.com.\n"
        'example.com descriptive text "v=spf1"\n'
        "alias.example.com is an alias for target.example.com.\n"
        "example.com name server ns.example.com.\n"
        "1.2.3.4.in-addr.arpa domain name pointer host.example.com.\n"
        "example.com has IPv6 address ::1\n"
        "example.com has address 1.2.3.4\n"
    )
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(stdout=host_output)
    )
    code, out, _ = cli("lookup", ["--type", "MX", "example.com"])
    assert code == EXIT_SUCCESS and len(table(out)) >= 6
    assert table(out)[0]["value"] == "10 mx.example.com."
    for rtype, expected_value in (
        ("CNAME", "target.example.com"),
        ("NS", "ns.example.com"),
        ("PTR", "host.example.com"),
    ):
        code, out, err = cli("lookup", ["--type", rtype, "example.com"])
        assert code == EXIT_SUCCESS and err == ""
        rows = table(out)
        assert rows and all(row["type"] == rtype for row in rows)
        assert expected_value in {row["value"] for row in rows}
    code, _, err = cli("lookup", ["--type", "MX", "missing"])
    assert code == EXIT_SUCCESS

    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=0, stdout="")
    )
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=1, stderr="host failed")
    )
    code, _, err = cli("lookup", ["--type", "MX", "example.com"])
    assert code == EXIT_ERROR and "host failed" in err

    monkeypatch.setattr(lookup_module.shutil, "which", lambda name: None)
    code, _, err = cli("lookup", ["--type", "MX", "example.com"])
    assert code == EXIT_ERROR and "no DNS query tool" in err
