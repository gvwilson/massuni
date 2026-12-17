"""Coverage tests for remaining branch paths."""

from __future__ import annotations

import gzip
import importlib
import json
import os
import sys
import tarfile
from types import SimpleNamespace
from typing import Any

import pytest

from massuni import utils
from massuni.utils import EXIT_ERROR, EXIT_SUCCESS

fetch_module = importlib.import_module("massuni.fetch")
interfaces_module = importlib.import_module("massuni.interfaces")
lookup_module = importlib.import_module("massuni.lookup")
signal_module = importlib.import_module("massuni.signal")
system_module = importlib.import_module("massuni.system")


def fake_proc(
    stdout: str = "", returncode: int = 0, stderr: str = ""
) -> SimpleNamespace:
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def write_bytes(path: str, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)


def wire(rows: list[dict[str, Any]]) -> str:
    return "#table\n" + json.dumps(rows) + "\n"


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


def test_archive_interactive_overwrite_accepts(cli, table, workdir: str) -> None:
    src = f"{workdir}/a.txt"
    write_text(src, "hello")
    archive = f"{workdir}/out.tar"
    code, _, _ = cli("archive", [src, "--create", "--file", archive])
    assert code == EXIT_SUCCESS
    code, out, _ = cli(
        "archive", ["--interactive", src, "--create", "--file", archive], stdin="y\n"
    )
    assert code == EXIT_SUCCESS
    assert table(out)[0]["path"] == archive


def test_archive_extract_skips_directory_member(cli, table, workdir: str) -> None:
    src = f"{workdir}/a.txt"
    write_text(src, "hello")
    archive = f"{workdir}/dirs.tar"
    with tarfile.open(archive, "w") as handle:
        info = tarfile.TarInfo("folder")
        info.type = tarfile.DIRTYPE
        handle.addfile(info)
        handle.add(src, arcname="a.txt")
    dest = f"{workdir}/dest"
    code, out, err = cli("archive", ["--extract", archive, "--directory", dest])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"path": os.path.join(dest, "a.txt")}]


def test_expand_interactive_overwrite_accepts(cli, table, workdir: str) -> None:
    gz_path = f"{workdir}/a.gz"
    write_bytes(gz_path, gzip.compress(b"new"))
    out_path = f"{workdir}/a"
    write_text(out_path, "old")
    code, out, _ = cli("expand", ["--interactive", gz_path], stdin="y\n")
    assert code == EXIT_SUCCESS
    assert table(out) == [{"path": out_path}]
    with open(out_path, "rb") as handle:
        assert handle.read() == b"new"


def test_fetch_interactive_overwrite_accepts(
    monkeypatch, cli, scalar, workdir: str
) -> None:
    def fake_urlopen(request: Any, timeout: float) -> FakeResponse:
        return FakeResponse()

    monkeypatch.setattr(fetch_module.urllib.request, "urlopen", fake_urlopen)
    output_path = f"{workdir}/out.txt"
    write_text(output_path, "old")
    code, out, _ = cli(
        "fetch",
        ["--interactive", "--output", output_path, "https://example.com"],
        stdin="y\n",
    )
    assert code == EXIT_SUCCESS
    assert scalar(out) == output_path
    with open(output_path, "rb") as handle:
        assert handle.read() == b"hello"


def test_flatten_mixed_scalar_and_nested_field(cli, table) -> None:
    rows = [
        {"a": [1, 2], "b": {"x": 1}},
        {"a": 5, "b": {"x": 2}},
    ]
    code, out, err = cli("flatten", stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"a": 1, "b.x": 1},
        {"a": 2, "b.x": 1},
        {"a": 5, "b.x": 2},
    ]


def test_interfaces_parse_ifconfig_edge_branches() -> None:
    sample = (
        "\torphan\n"
        "lo0: flags=8049<UP>\n"
        "\tether\n"
        "\tinet\n"
        "\tjunk 1\n"
        "\tstatus:\n"
        "en0: flags=8010<DOWN>\n"
        "\tether aa:bb:cc:dd:ee:ff\n"
        "\tinet 10.0.0.1\n"
        "\tstatus: active\n"
    )
    parsed = interfaces_module._parse_ifconfig(sample)
    assert len(parsed) == 2
    assert parsed[0]["name"] == "lo0"
    assert parsed[0]["state"] == "up"
    assert parsed[0]["mac"] is None
    assert parsed[0]["addresses"] == []
    assert parsed[1]["name"] == "en0"
    assert parsed[1]["state"] == "down"
    assert parsed[1]["mac"] == "aa:bb:cc:dd:ee:ff"
    assert parsed[1]["addresses"] == ["10.0.0.1"]
    assert interfaces_module._parse_ifconfig("\tinet 1.2.3.4\n") == []


def test_interfaces_ifconfig_failure_uses_ip(monkeypatch, cli, table) -> None:
    def fake_run(argv: list[str]) -> SimpleNamespace:
        if argv[0] == "ifconfig":
            return fake_proc(returncode=1, stdout="ignored\n")
        return fake_proc(stdout="")

    monkeypatch.setattr(utils, "run_command", fake_run)
    code, out, err = cli("interfaces")
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == []


def test_lookup_blank_lines_and_unmatched_host_line(monkeypatch, cli, table) -> None:
    monkeypatch.setattr(lookup_module.shutil, "which", lambda name: "/usr/bin/dig")
    monkeypatch.setattr(
        utils,
        "run_command",
        lambda argv: fake_proc(stdout='\n"v=spf1"\n\n'),
    )
    code, out, err = cli("lookup", ["--type", "TXT", "example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"name": "example.com", "type": "TXT", "value": "v=spf1"}]

    def host_which(name: str) -> str | None:
        if name == "host":
            return "/usr/bin/host"
        return None

    monkeypatch.setattr(lookup_module.shutil, "which", host_which)
    host_output = "noise line\nanother noise line\nexample.com has address 1.2.3.4\n"
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(stdout=host_output)
    )
    code, out, err = cli("lookup", ["--type", "CNAME", "example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [{"name": "example.com", "type": "CNAME", "value": "1.2.3.4"}]


def test_replace_field_with_non_string_value(cli, table) -> None:
    rows = [{"a": "x", "b": 123}]
    code, out, err = cli("replace", ["x", "y", "--field", "b"], stdin=wire(rows))
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == rows


def test_seq_float_direction_out_of_range(cli, table) -> None:
    code, out, err = cli("seq", ["2.5", "0.5", "1.0"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == []


def test_signal_multiple_process_names_reuses_process_table(
    monkeypatch, cli, table
) -> None:
    rows = [
        {
            "pid": 10,
            "ppid": 1,
            "user": "alice",
            "cpu": 1.0,
            "mem": 0.5,
            "command": "/usr/bin/python app.py",
        },
        {
            "pid": 20,
            "ppid": 1,
            "user": "bob",
            "cpu": 2.0,
            "mem": 0.2,
            "command": "/bin/helper",
        },
    ]
    calls: list[tuple[int, int]] = []
    monkeypatch.setattr(utils, "process_rows", lambda: rows)
    monkeypatch.setattr(
        signal_module.os,
        "kill",
        lambda pid, number: calls.append((pid, number)),
    )
    code, out, err = cli("signal", ["python", "helper"])
    assert code == EXIT_SUCCESS and err == ""
    assert [row["pid"] for row in table(out)] == [10, 20]
    assert calls == [(10, 15), (20, 15)]


def test_system_uptime_sysctl_failures(monkeypatch, fake_fs, cli, table) -> None:
    monkeypatch.setattr(system_module.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(system_module.platform, "release", lambda: "24.0")
    monkeypatch.setattr(system_module.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(system_module.socket, "gethostname", lambda: "host")
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(returncode=1, stdout="")
    )
    code, out, err = cli("system")
    assert code == EXIT_SUCCESS and err == ""
    assert table(out)[0]["uptime"] is None
    monkeypatch.setattr(
        utils, "run_command", lambda argv: fake_proc(stdout="no match here")
    )
    code, out, err = cli("system")
    assert code == EXIT_SUCCESS and err == ""
    assert table(out)[0]["uptime"] is None


def test_trace_hop_with_only_times(monkeypatch, cli, table) -> None:
    sample = (
        "traceroute to example.com (93.184.216.34), 30 hops max\n"
        " 1  1.234 ms  2.000 ms\n"
    )
    monkeypatch.setattr(utils, "run_command", lambda argv: fake_proc(stdout=sample))
    code, out, err = cli("trace", ["example.com"])
    assert code == EXIT_SUCCESS and err == ""
    assert table(out) == [
        {"hop": 1, "host": None, "address": None, "times": [1.234, 2.0]}
    ]


def test_run_tool_oserror_without_filename(monkeypatch, capsys) -> None:
    def fail() -> int:
        raise OSError("plain error")

    monkeypatch.setattr(sys, "argv", ["branchtool"])
    with pytest.raises(SystemExit) as excinfo:
        utils.run_tool(fail)
    assert excinfo.value.code == EXIT_ERROR
    assert capsys.readouterr().err.strip() == "branchtool: plain error"


def test_expression_number_rejects_non_string_non_number() -> None:
    with pytest.raises(utils.ExpressionError, match="requires a number"):
        utils.eval_expr("missing + 1", {})
