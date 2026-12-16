"""Coverage tests for help._collect edge branches."""

from __future__ import annotations

import builtins

from massuni import help as help_module


def test_collect_skips_non_files(monkeypatch) -> None:
    monkeypatch.setattr(help_module.os, "listdir", lambda path: ["fake.py"])
    monkeypatch.setattr(help_module.os.path, "isfile", lambda path: False)
    assert help_module._collect() == []


def test_collect_skips_unreadable_files(monkeypatch) -> None:
    monkeypatch.setattr(help_module.os, "listdir", lambda path: ["bad.py"])
    monkeypatch.setattr(help_module.os.path, "isfile", lambda path: True)

    def fake_open(path, *args, **kwargs):
        raise OSError("unreadable")

    monkeypatch.setattr(builtins, "open", fake_open)
    assert help_module._collect() == []
