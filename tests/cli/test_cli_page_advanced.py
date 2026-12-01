# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI tests for screenshot, upload, drag, dialog, and eval commands."""

from __future__ import annotations

import io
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


def test_cli_page_phase2b_commands(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    """Verify `cbu page screenshot|upload|drag|dialog` CLI commands and formatters."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)
    sample_file = tmp_path / "doc.txt"
    sample_file.write_text("hello", encoding="utf-8")
    shot_file = tmp_path / "shot.png"

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with running_daemon(service, socket_path):
            assert cli.main(["--socket", sock, "page", "goto", "https://p2b.test", "--json"]) == 0
            assert (
                cli.main(["--socket", sock, "page", "axtree", "--interactive-only", "--json"]) == 0
            )
            capsys.readouterr()

            assert cli.main(["--socket", sock, "page", "screenshot", "--path", str(shot_file)]) == 0
            shot_text = capsys.readouterr().out
            assert "image: png" in shot_text
            assert shot_file.exists()

            assert (
                cli.main(["--socket", sock, "page", "upload", "#file-input", str(sample_file)]) == 0
            )
            upload_text = capsys.readouterr().out
            assert "files (1): doc.txt" in upload_text

            assert (
                cli.main(["--socket", sock, "page", "drag", "e1", "#country", "--steps", "3"]) == 0
            )
            drag_text = capsys.readouterr().out
            assert "drag: ref=e1" in drag_text

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "page",
                        "dialog",
                        "accept",
                        "--prompt-text",
                        "yes",
                        "--json",
                    ]
                )
                == 0
            )
            dlg_payload = json.loads(capsys.readouterr().out)
            assert dlg_payload["data"]["armed"] is True

            assert cli.main(["--socket", sock, "page", "dialog", "status"]) == 0
            assert "dialog: action=status" in capsys.readouterr().out


def test_cli_page_eval_command(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify `cbu page eval` inline, --arg, --ref, --file, --stdin, and error paths."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)
    js_file = tmp_path / "script.js"
    js_file.write_text("(arg) => ({echo: arg})", encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with running_daemon(service, socket_path):
            assert (
                cli.main(["--socket", sock, "page", "goto", "https://eval-cli.test", "--json"]) == 0
            )
            assert (
                cli.main(["--socket", sock, "page", "axtree", "--interactive-only", "--json"]) == 0
            )
            capsys.readouterr()

            assert cli.main(["--socket", sock, "page", "eval", "document.title"]) == 0
            eval_text = capsys.readouterr().out
            assert 'result (string): "Title for https://eval-cli.test"' in eval_text

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "page",
                        "eval",
                        "--file",
                        str(js_file),
                        "--arg",
                        '{"k": 2}',
                        "--json",
                    ]
                )
                == 0
            )
            file_payload = json.loads(capsys.readouterr().out)
            assert file_payload["data"]["result"] == {"echo": {"k": 2}, "has_arg": True}

            monkeypatch.setattr("sys.stdin", io.StringIO("() => location.href"))
            assert cli.main(["--socket", sock, "page", "eval", "--stdin", "--json"]) == 0
            stdin_payload = json.loads(capsys.readouterr().out)
            assert stdin_payload["data"]["result"] == "https://eval-cli.test"

            assert (
                cli.main(
                    ["--socket", sock, "page", "eval", "el.innerText", "--ref", "e1", "--json"]
                )
                == 0
            )
            ref_payload = json.loads(capsys.readouterr().out)
            assert ref_payload["data"]["result"] == "Submit"

            assert cli.main(["--socket", sock, "page", "eval", "--json"]) == 1
            bad_payload = json.loads(capsys.readouterr().out)
            assert bad_payload["error"]["code"] == "INVALID_REQUEST"
