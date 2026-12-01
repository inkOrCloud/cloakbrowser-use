# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI tests for page interaction subcommands."""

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


def test_cli_page_interaction_commands(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify all 13 `cbu page` Phase 2A interaction subcommands."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with running_daemon(service, socket_path):
            assert cli.main(["--socket", sock, "page", "goto", "https://form1.test", "--json"]) == 0
            assert cli.main(["--socket", sock, "page", "goto", "https://form2.test", "--json"]) == 0
            assert (
                cli.main(["--socket", sock, "page", "axtree", "--interactive-only", "--json"]) == 0
            )
            capsys.readouterr()

            assert cli.main(["--socket", sock, "page", "hover", "@e1", "--json"]) == 0
            assert cli.main(["--socket", sock, "page", "click", "e1", "--json"]) == 0
            assert cli.main(["--socket", sock, "page", "fill", "e2", "agent query", "--json"]) == 0
            assert cli.main(["--socket", sock, "page", "type", "!", "--json"]) == 0
            assert cli.main(["--socket", sock, "page", "press", "Enter", "--json"]) == 0
            capsys.readouterr()

            assert (
                cli.main(["--socket", sock, "page", "select", "#country", "--label", "Beijing"])
                == 0
            )
            select_text = capsys.readouterr().out
            assert "selected: cn" in select_text

            assert cli.main(["--socket", sock, "page", "check", "#agree", "--json"]) == 0
            check_data = json.loads(capsys.readouterr().out)["data"]
            assert check_data["checked"] is True
            assert check_data["changed"] is True

            assert cli.main(["--socket", sock, "page", "uncheck", "#agree", "--json"]) == 0
            assert json.loads(capsys.readouterr().out)["data"]["checked"] is False

            assert cli.main(["--socket", sock, "page", "scroll", "down", "--amount", "200"]) == 0
            scroll_text = capsys.readouterr().out
            assert "scroll:" in scroll_text

            assert cli.main(["--socket", sock, "page", "back", "--json"]) == 0
            assert json.loads(capsys.readouterr().out)["data"]["url"] == "https://form1.test"

            assert cli.main(["--socket", sock, "page", "forward", "--json"]) == 0
            assert json.loads(capsys.readouterr().out)["data"]["url"] == "https://form2.test"

            assert cli.main(["--socket", sock, "page", "reload", "--json"]) == 0
            assert json.loads(capsys.readouterr().out)["data"]["navigated"] is True

            assert (
                cli.main(["--socket", sock, "page", "wait", "--ms", "1", "--text", "Submit"]) == 0
            )
            wait_text = capsys.readouterr().out
            assert "waited:" in wait_text


def test_cli_page_interaction_error_handling(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify invalid CLI target usage and missing element refs return exit code 1."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with running_daemon(service, socket_path):
            assert cli.main(["--socket", sock, "page", "fill", "only-one-arg", "--json"]) == 1
            bad_fill = json.loads(capsys.readouterr().out)
            assert bad_fill["error"]["code"] == "INVALID_REQUEST"

            assert cli.main(["--socket", sock, "page", "click", "e999", "--json"]) == 1
            missing_ref = json.loads(capsys.readouterr().out)
            assert missing_ref["error"]["code"] == "ELEMENT_NOT_FOUND"
