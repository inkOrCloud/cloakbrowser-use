# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for interaction errors, navigation side effects, waits, and async daemon e2e."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient, format_response
from cloakbrowser_use.protocol import (
    AxTreeOptions,
    ClickOptions,
    ElementNotFoundError,
    ElementTarget,
    ErrorCode,
    FillOptions,
    LoadState,
    WaitOptions,
)
from cloakbrowser_use.service import BrowserService, DaemonServer

_EXPECTED_TYPED_LEN = 11
_EXPECTED_SELECT_COUNT = 2


def test_interaction_errors_stale_zero_size_and_timeout() -> None:
    """Verify stale ref, zero-area node, and wait timeout error codes."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("errs")
        sess.goto("https://errs.test")
        page = driver.connections[0].tab_page("t1")
        page.enable_form_ax_nodes()
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        zero_resp = sess.page_click(ClickOptions(target=ElementTarget(ref="e5")))
        page.detached_nodes.add(9)
        stale_resp = sess.page_click(ClickOptions(target=ElementTarget(ref="e1")))
        timeout_resp = sess.page_wait(WaitOptions(selector="#never-appears", timeout_ms=20))

    assert not zero_resp.ok
    assert zero_resp.error is not None
    assert zero_resp.error.code is ErrorCode.ELEMENT_NOT_ACTIONABLE
    assert not stale_resp.ok
    assert stale_resp.error is not None
    assert stale_resp.error.code is ErrorCode.ELEMENT_NOT_FOUND
    assert stale_resp.error.details is not None
    assert stale_resp.error.details["stale"] is True
    assert not timeout_resp.ok
    assert timeout_resp.error is not None
    assert timeout_resp.error.code is ErrorCode.TIMEOUT


def test_navigation_side_effects_popups_history_and_wait() -> None:
    """Verify url_changed ref invalidation, popup tab detection, history nav, and wait."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("side-effects")
        sess.goto("https://page1.test")
        page = driver.connections[0].tab_page("t1")
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        popup_resp = sess.page_click(ClickOptions(target=ElementTarget(selector="#popup-link")))
        page.nav_target_url = "https://page2.test"
        nav_resp = sess.page_click(ClickOptions(target=ElementTarget(ref="e1")))

        conn = driver.connections[0]
        try:
            conn.resolve_ref("e1")
            resolved_after_nav = True
        except ElementNotFoundError:
            resolved_after_nav = False

        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok
        back_resp = sess.page_back()
        fwd_resp = sess.page_forward()
        reload_resp = sess.page_reload()
        wait_resp = sess.page_wait(
            WaitOptions(
                duration_ms=1,
                load_state=LoadState.LOAD,
                selector="#submit-btn",
                text="Hello World",
                url="https://page2.test",
            )
        )

    assert popup_resp.ok
    assert popup_resp.data is not None
    assert popup_resp.data["new_tabs"] == ["t2"]
    assert nav_resp.ok
    assert nav_resp.data is not None
    assert nav_resp.data["url_changed"] is True
    assert nav_resp.data["refs_invalidated"] is True
    assert not resolved_after_nav
    assert back_resp.data is not None
    assert back_resp.data["url"] == "https://page1.test"
    assert back_resp.data["refs_invalidated"] is True
    assert fwd_resp.data is not None
    assert fwd_resp.data["url"] == "https://page2.test"
    assert reload_resp.data is not None
    assert reload_resp.data["navigated"] is True
    assert reload_resp.data["refs_invalidated"] is True
    assert wait_resp.ok
    assert wait_resp.data is not None
    assert len(wait_resp.data["matched"]) >= _EXPECTED_SELECT_COUNT
    formatted = format_response(nav_resp, as_json=False)
    assert "OK page.click" in formatted
    assert "url: https://page2.test (changed)" in formatted
    assert "refs_invalidated: true" in formatted


def test_async_daemon_interaction_e2e() -> None:
    """Verify interaction actions work end-to-end via AsyncAgentClient and DaemonServer."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def exercise(socket_path: Path) -> None:
        server = DaemonServer(service=service, socket_path=socket_path)
        await server.start()
        try:
            async with AsyncAgentClient.connect(socket_path, auto_start=False) as client:
                sess = client.session("e2e-interact")
                await sess.goto("https://daemon-interact.test")
                assert (await sess.page_axtree()).ok
                fill_resp = await sess.page_fill(
                    FillOptions(target=ElementTarget(ref="e2"), text="daemon text")
                )
                wait_resp = await sess.page_wait(WaitOptions(duration_ms=1))
                assert fill_resp.ok
                assert fill_resp.data is not None
                assert fill_resp.data["text_length"] == _EXPECTED_TYPED_LEN
                assert wait_resp.ok
                await sess.close()
        finally:
            await server.stop()

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        asyncio.run(exercise(Path(tmpdir) / "d.sock"))
