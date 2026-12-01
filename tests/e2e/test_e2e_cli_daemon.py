# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: the `cbu` CLI driving a real detached daemon and CloakBrowser over a Unix socket."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from cloakbrowser_use.interaction.cli import main

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from tests.e2e.e2e_server import FixtureServer

TWO_TABS = 2
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _run(socket_path: Path, *args: str) -> tuple[int, dict[str, object]]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([*args, "--socket", str(socket_path), "--json"])
    assert out.getvalue().strip(), f"no stdout (rc={code})"
    return code, json.loads(out.getvalue())


@pytest.fixture(scope="module")
def cbu() -> Iterator[Callable[..., tuple[int, dict[str, object]]]]:
    """Run CLI commands against a private daemon that is always stopped afterwards."""
    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"

        def run(*args: str) -> tuple[int, dict[str, object]]:
            return _run(socket_path, *args)

        try:
            yield run
        finally:
            _run(socket_path, "daemon", "stop")


def _data(result: tuple[int, dict[str, object]]) -> dict[str, object]:
    code, payload = result
    assert code == 0, payload
    assert payload["ok"] is True, payload
    data = payload["data"]
    assert isinstance(data, dict)
    return data


def test_daemon_start_status_stop(cbu: Callable[..., tuple[int, dict[str, object]]]) -> None:
    """The daemon survives the starting CLI process and stops on request."""
    _, before = cbu("daemon", "status")
    assert before["running"] is False

    code, started = cbu("daemon", "start")
    assert code == 0
    assert started["running"] is True

    _, status = cbu("daemon", "status")
    assert status["running"] is True
    assert status["session_count"] == 0


def test_cli_drives_a_real_page(
    cbu: Callable[..., tuple[int, dict[str, object]]], site: FixtureServer, tmp_path: Path
) -> None:
    """goto, click, fill, eval, wait, and screenshot work end to end via the CLI."""
    session = ("--session", "cli-e2e")
    goto = _data(cbu("page", "goto", site.url("index.html"), *session))
    assert goto["title"] == "CBU Index"

    _data(cbu("page", "click", "#counter", *session))
    evaluated = _data(
        cbu("page", "eval", "document.getElementById('counter').textContent", *session)
    )
    assert evaluated["result"] == "Clicked 1"

    _data(cbu("page", "goto", site.url("forms.html"), *session))
    _data(cbu("page", "fill", "#name", "Ada", *session))
    typed = _data(cbu("page", "eval", "document.getElementById('name').value", *session))
    assert typed["result"] == "Ada"

    _data(cbu("page", "wait", "--selector", "#submit", "--state", "visible", *session))

    shot = tmp_path / "cli.png"
    _data(cbu("page", "screenshot", "--path", str(shot), *session))
    assert shot.read_bytes().startswith(PNG_MAGIC)


def test_cli_snapshot_refs_and_tabs(
    cbu: Callable[..., tuple[int, dict[str, object]]], site: FixtureServer
) -> None:
    """Axtree refs feed later commands and tab commands manage real tabs."""
    session = ("--session", "cli-refs")
    _data(cbu("page", "goto", site.url("inspect.html"), *session))
    tree = _data(cbu("page", "axtree", "--interactive-only", *session))
    assert tree["ref_count"] > 0

    created = _data(cbu("tab", "create", site.url("page2.html"), *session))
    assert created["tab_id"] == "t2"
    listing = _data(cbu("tab", "list", *session))
    assert listing["count"] == TWO_TABS
    _data(cbu("tab", "close", "t2", *session))

    info = _data(cbu("session", "info", *session))
    assert info["tab_count"] == 1
    _data(cbu("session", "close", *session))


def test_cli_reports_structured_errors(
    cbu: Callable[..., tuple[int, dict[str, object]]], site: FixtureServer
) -> None:
    """Failures exit non-zero with a machine-readable error code."""
    session = ("--session", "cli-err")
    _data(cbu("page", "goto", site.url("index.html"), *session))
    code, payload = cbu("page", "eval", "throw new Error('boom')", *session)
    assert code != 0
    assert payload["ok"] is False
    assert payload["error"]["code"] == "EVAL_ERROR"
