# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI tests for the extended `cbu session info` output."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from tests.cli.daemon_helpers import running_daemon
from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import cli
from cloakbrowser_use.service import BrowserService

if TYPE_CHECKING:
    import pytest


def test_cli_session_info_text_json_and_no_tabs(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify `session info` renders text, JSON status, and honors --no-tabs."""
    service = BrowserService(driver=FakeBrowserDriver())

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with running_daemon(service, socket_path):
            create = ["--socket", sock, "session", "create", "--session", "s1", "--json"]
            assert cli.main(create) == 0
            goto = ["--socket", sock, "goto", "https://cli.test", "--session", "s1", "--json"]
            assert cli.main(goto) == 0
            capsys.readouterr()

            assert cli.main(["--socket", sock, "session", "info", "--session", "s1"]) == 0
            text = capsys.readouterr().out
            assert text.startswith("OK session.info (session=s1")
            assert "state: idle" in text
            assert "mode: launch_shared" in text
            assert "connected: yes" in text
            assert "tabs: 1" in text
            assert "* t1  https://cli.test  refs=0" in text

            json_args = ["--socket", sock, "session", "info", "--session", "s1", "--json"]
            assert cli.main(json_args) == 0
            data = json.loads(capsys.readouterr().out)["data"]
            assert data["state"] == "idle"
            assert data["config"]["cdp_url"] is None
            assert data["tabs"][0]["url"] == "https://cli.test"

            assert cli.main([*json_args, "--no-tabs"]) == 0
            no_tabs = json.loads(capsys.readouterr().out)["data"]
            assert no_tabs["tabs"] is None
            assert no_tabs["tab_count"] == 1

            assert (
                cli.main(["--socket", sock, "session", "info", "--session", "s1", "--no-tabs"]) == 0
            )
            assert "* t1" not in capsys.readouterr().out
