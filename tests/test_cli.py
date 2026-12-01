# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI tests verifying command parsing, --json envelopes, and daemon session reuse."""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import tempfile
import threading
from pathlib import Path
from typing import TYPE_CHECKING

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import cli
from cloakbrowser_use.service import BrowserService, DaemonServer

if TYPE_CHECKING:
    from collections.abc import Iterator

    import pytest


@contextlib.contextmanager
def _running_daemon(service: BrowserService, socket_path: Path) -> Iterator[None]:
    ready = threading.Event()
    loop_holder: dict[str, asyncio.AbstractEventLoop] = {}
    server_holder: dict[str, DaemonServer] = {}

    def serve_daemon() -> None:
        async def runner() -> None:
            server = DaemonServer(service=service, socket_path=socket_path)
            server_holder["server"] = server
            loop_holder["loop"] = asyncio.get_running_loop()
            await server.start()
            ready.set()
            await server.serve_forever()

        asyncio.run(runner())

    thread = threading.Thread(target=serve_daemon, daemon=True)
    thread.start()
    assert ready.wait(timeout=3.0)
    try:
        yield
    finally:
        loop = loop_holder.get("loop")
        server = server_holder.get("server")
        if thread.is_alive() and loop is not None and server is not None and not loop.is_closed():
            fut = asyncio.run_coroutine_threadsafe(server.stop(), loop)
            fut.result(timeout=3.0)
        thread.join(timeout=3.0)


def test_cli_info_json_without_daemon(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify `cbu info --json` works cleanly without starting a background daemon."""
    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        exit_code = cli.main(["--socket", str(socket_path), "info", "--json"])
        assert exit_code == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["action"] == "system.info"
    assert payload["data"]["name"] == "cloakbrowser-use"
    assert payload["data"]["version"] == "0.1.0"


def test_cli_session_and_page_commands_reuse_daemon_connection(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify sequential CLI invocations share one daemon session and CDP connection."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with _running_daemon(service, socket_path):
            assert cli.main(["--socket", sock, "daemon", "status", "--json"]) == 0
            assert json.loads(capsys.readouterr().out)["running"] is True

            assert (
                cli.main(["--socket", sock, "session", "create", "--session", "s1", "--json"]) == 0
            )
            s1_data = json.loads(capsys.readouterr().out)["data"]
            browser_id = s1_data["browser_id"]
            conn_id = s1_data["connection_id"]

            assert (
                cli.main(
                    ["--socket", sock, "goto", "https://cli.test", "--session", "s1", "--json"]
                )
                == 0
            )
            goto_meta = json.loads(capsys.readouterr().out)["meta"]
            assert goto_meta["browser_id"] == browser_id
            assert goto_meta["connection_id"] == conn_id

            assert cli.main(["--socket", sock, "page-info", "--session", "s1", "--json"]) == 0
            page_data = json.loads(capsys.readouterr().out)
            assert page_data["data"]["url"] == "https://cli.test"
            assert page_data["meta"]["connection_id"] == conn_id

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "cdp",
                        "Browser.getVersion",
                        "--params",
                        "{}",
                        "--session",
                        "s1",
                        "--json",
                    ]
                )
                == 0
            )
            assert json.loads(capsys.readouterr().out)["meta"]["connection_id"] == conn_id

            assert (
                cli.main(["--socket", sock, "session", "close", "--session", "s1", "--json"]) == 0
            )
            capsys.readouterr()

            assert cli.main(["--socket", sock, "session", "info", "--session", "s1", "--json"]) == 1
            missing_data = json.loads(capsys.readouterr().out)
            assert missing_data["ok"] is False
            assert missing_data["error"]["code"] == "SESSION_NOT_FOUND"

            assert cli.main(["--socket", sock, "daemon", "stop", "--json"]) == 0
            assert json.loads(capsys.readouterr().out)["ok"] is True


def test_cli_session_create_shared_and_isolated_modes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify CLI --mode launch_shared vs --mode launch_isolated behavior."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with _running_daemon(service, socket_path):
            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "session",
                        "create",
                        "--session",
                        "a",
                        "--mode",
                        "launch_shared",
                        "--json",
                    ]
                )
                == 0
            )
            a_data = json.loads(capsys.readouterr().out)["data"]

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "session",
                        "create",
                        "--session",
                        "b",
                        "--mode",
                        "launch_shared",
                        "--json",
                    ]
                )
                == 0
            )
            b_data = json.loads(capsys.readouterr().out)["data"]

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "session",
                        "create",
                        "--session",
                        "c",
                        "--mode",
                        "launch_isolated",
                        "--json",
                    ]
                )
                == 0
            )
            c_data = json.loads(capsys.readouterr().out)["data"]

            assert a_data["browser_id"] == b_data["browser_id"]
            assert a_data["connection_id"] != b_data["connection_id"]
            assert c_data["browser_id"] != a_data["browser_id"]
            assert c_data["connection_id"] != a_data["connection_id"]


def test_cli_tab_commands(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify `cbu tab list|create|switch|close` commands against a running daemon."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with _running_daemon(service, socket_path):
            assert cli.main(["--socket", sock, "goto", "https://tab1.test", "--json"]) == 0
            capsys.readouterr()

            assert cli.main(["--socket", sock, "tab", "create", "https://tab2.test", "--json"]) == 0
            t2_data = json.loads(capsys.readouterr().out)["data"]
            assert t2_data["tab_id"] == "t2"
            assert t2_data["active"] is True

            assert (
                cli.main(
                    [
                        "--socket",
                        sock,
                        "tab",
                        "create",
                        "https://tab3.test",
                        "--background",
                        "--json",
                    ]
                )
                == 0
            )
            t3_data = json.loads(capsys.readouterr().out)["data"]
            assert t3_data["tab_id"] == "t3"
            assert t3_data["active"] is False

            assert cli.main(["--socket", sock, "tab", "list", "--json"]) == 0
            list_data = json.loads(capsys.readouterr().out)["data"]
            assert list_data["active_tab_id"] == "t2"
            assert [tab["tab_id"] for tab in list_data["tabs"]] == ["t1", "t2", "t3"]

            assert cli.main(["--socket", sock, "tab", "switch", "t1", "--json"]) == 0
            switch_data = json.loads(capsys.readouterr().out)["data"]
            assert switch_data["tab_id"] == "t1"
            assert switch_data["url"] == "https://tab1.test"

            assert cli.main(["--socket", sock, "tab", "close", "t3", "--json"]) == 0
            assert cli.main(["--socket", sock, "tab", "close", "t2", "--json"]) == 0
            capsys.readouterr()

            assert cli.main(["--socket", sock, "tab", "close", "t1", "--json"]) == 1
            err_payload = json.loads(capsys.readouterr().out)
            assert err_payload["error"]["code"] == "INVALID_REQUEST"


def test_cli_page_subcommands_and_concise_formatting(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify `cbu page <goto|info|state|dom|axtree>` and non-JSON agent formatting."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with _running_daemon(service, socket_path):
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


def test_cli_page_interaction_commands(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify all 13 `cbu page` Phase 2A interaction subcommands."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        socket_path = Path(tmpdir) / "d.sock"
        sock = str(socket_path)
        with _running_daemon(service, socket_path):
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
        with _running_daemon(service, socket_path):
            assert cli.main(["--socket", sock, "page", "fill", "only-one-arg", "--json"]) == 1
            bad_fill = json.loads(capsys.readouterr().out)
            assert bad_fill["error"]["code"] == "INVALID_REQUEST"

            assert cli.main(["--socket", sock, "page", "click", "e999", "--json"]) == 1
            missing_ref = json.loads(capsys.readouterr().out)
            assert missing_ref["error"]["code"] == "ELEMENT_NOT_FOUND"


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
        with _running_daemon(service, socket_path):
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
        with _running_daemon(service, socket_path):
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
