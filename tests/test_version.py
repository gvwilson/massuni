"""Test that the massuni package exposes a version number."""

import re

import massuni


def test_has_version() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", massuni.__version__)
