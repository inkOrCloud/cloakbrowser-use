# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for daemon e2e inspection and CLI formatting."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AsyncAgentClient, format_response
from cloakbrowser_use.protocol import (
    ActionRequest,
    ActionResponse,
)
from cloakbrowser_use.service import BrowserService, DaemonServer


def test_async_client_and_daemon_e2e_reuse_connection() -> None:
    """Verify AsyncAgentClient and DaemonServer execute page inspection on one connection."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def exercise() -> None:
        with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
            socket_path = Path(tmpdir) / "d.sock"
            server = DaemonServer(service=service, socket_path=socket_path)
            await server.start()
            try:
                async with AsyncAgentClient.connect(socket_path, auto_start=False) as client:
                    sess = client.session("e2e")
                    r_goto = await sess.goto("https://e2e.test")
                    r_state = await sess.page_state()
                    r_dom = await sess.page_dom()
                    r_ax = await sess.page_axtree()
                    assert r_goto.ok
                    assert r_state.ok
                    assert r_dom.ok
                    assert r_ax.ok
                    assert (
                        r_goto.meta["connection_id"]
                        == r_state.meta["connection_id"]
                        == r_dom.meta["connection_id"]
                        == r_ax.meta["connection_id"]
                    )
            finally:
                await server.stop()

    asyncio.run(exercise())


def test_formatter_outputs_for_page_inspection() -> None:
    """Verify concise formatter output for page.state, page.dom, and page.axtree."""
    req_dom = ActionRequest(action="page.dom", session_id="s1")
    resp_dom = ActionResponse.success(
        req_dom,
        data={
            "format": "tree",
            "snapshot_id": "snap_1",
            "ref_count": 1,
            "node_count": 2,
            "truncated": False,
            "root": {
                "tag": "main",
                "children": [
                    {
                        "tag": "button",
                        "ref": "e1",
                        "attributes": {"id": "go"},
                        "text": "Go",
                    }
                ],
            },
        },
        meta={"browser_id": "proc_1", "connection_id": "cdp_1", "tab_id": "t1"},
    )
    rendered_dom = format_response(resp_dom, as_json=False)
    assert "OK page.dom" in rendered_dom
    assert '[e1] <button id="go"> "Go"' in rendered_dom

    resp_text = ActionResponse.success(
        req_dom,
        data={"format": "text", "text": "Hello World", "total_chars": 11, "truncated": False},
    )
    assert "Hello World" in format_response(resp_text, as_json=False)

    req_ax = ActionRequest(action="page.axtree", session_id="s1")
    resp_ax = ActionResponse.success(
        req_ax,
        data={
            "snapshot_id": "snap_2",
            "ref_count": 1,
            "node_count": 2,
            "total_raw_nodes": 5,
            "compact": True,
            "truncated": False,
            "root": {
                "role": "RootWebArea",
                "name": "Home",
                "children": [
                    {
                        "ref": "e1",
                        "role": "link",
                        "name": "Docs",
                        "properties": {"focusable": True},
                    }
                ],
            },
        },
    )
    rendered_ax = format_response(resp_ax, as_json=False)
    assert '[e1] link "Docs" (focusable)' in rendered_ax
