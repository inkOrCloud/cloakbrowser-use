# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI tests for page inspection subcommands."""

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


def test_cli_page_subcommands_and_concise_formatting(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify `cbu page <goto|info|state|dom|axtree>` and non-JSON agent formatting."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with running_daemon(service, socket_path):
            assert (
                cli.main(["--socket", sock, "page", "goto", "https://inspect.test", "--json"]) == 0
            )
            goto_payload = json.loads(capsys.readouterr().out)
            conn_id = goto_payload["meta"]["connection_id"]

            assert cli.main(["--socket", sock, "page", "info", "--json"]) == 0
            info_payload = json.loads(capsys.readouterr().out)
            assert info_payload["data"]["url"] == "https://inspect.test"
            assert info_payload["meta"]["connection_id"] == conn_id

            assert cli.main(["--socket", sock, "page", "state", "--json"]) == 0
            state_payload = json.loads(capsys.readouterr().out)
            assert state_payload["action"] == "page.state"
            assert state_payload["data"]["ready_state"] == "complete"
            assert state_payload["meta"]["connection_id"] == conn_id

            assert cli.main(["--socket", sock, "page", "state"]) == 0
            state_text = capsys.readouterr().out
            assert "OK page.state" in state_text
            assert "viewport: 1280x720" in state_text

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "page",
                        "dom",
                        "--format",
                        "tree",
                        "--selector",
                        "#app",
                        "--json",
                    ]
                )
                == 0
            )
            dom_payload = json.loads(capsys.readouterr().out)
            assert dom_payload["data"]["root"]["tag"] == "main"
            assert dom_payload["data"]["ref_count"] >= 1

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "page",
                        "dom",
                        "--selector",
                        "#missing",
                        "--json",
                    ]
                )
                == 1
            )
            dom_err = json.loads(capsys.readouterr().out)
            assert dom_err["error"]["code"] == "ELEMENT_NOT_FOUND"

            assert cli.main(["--socket", sock, "page", "axtree", "--interactive-only"]) == 0
            ax_text = capsys.readouterr().out
            assert "OK page.axtree" in ax_text
            assert 'button "Submit"' in ax_text

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "page",
                        "axtree",
                        "--raw",
                        "--no-compact",
                        "--no-refs",
                        "--json",
                    ]
                )
                == 0
            )
            ax_raw = json.loads(capsys.readouterr().out)
            assert ax_raw["data"]["raw"] is True
            assert ax_raw["data"]["ref_count"] == 0
