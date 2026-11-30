# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for multi-tab management across service, CloakBrowserConnection, and SDK."""

from __future__ import annotations

import asyncio

import pytest
from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient
from cloakbrowser_use.protocol import (
    ErrorCode,
    InvalidRequestError,
    SessionMode,
    TabNotFoundError,
)
from cloakbrowser_use.service import BrowserService
from cloakbrowser_use.service.driver import CloakBrowserConnection, ConnectionHandles

EXPECTED_TWO_TABS = 2
EXPECTED_THREE_TABS = 3


def test_sdk_tab_lifecycle_reuses_same_cdp_connection() -> None:
    """Verify list, create, switch, and close tabs operate on one CDP connection."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("tabs")
        r_goto1 = sess.goto("https://one.test")
        r_t2 = sess.create_tab("https://two.test")
        r_t3 = sess.create_tab("https://three.test", activate=False)

        assert r_goto1.ok
        assert r_t2.ok
        assert r_t3.ok
        assert r_t2.data is not None
        assert r_t3.data is not None
        assert r_t2.data["tab_id"] == "t2"
        assert r_t2.data["active"] is True
        assert r_t3.data["tab_id"] == "t3"
        assert r_t3.data["active"] is False

        listed = sess.list_tabs()
        assert listed.ok
        assert listed.data is not None
        assert listed.data["count"] == EXPECTED_THREE_TABS
        assert listed.data["active_tab_id"] == "t2"

        switched = sess.switch_tab("t1")
        assert switched.ok
        assert switched.data is not None
        assert switched.data["tab_id"] == "t1"
        assert switched.data["url"] == "https://one.test"

        info = sess.page_info()
        assert info.ok
        assert info.data is not None
        assert info.data["tab_id"] == "t1"
        assert info.data["url"] == "https://one.test"

        # Closing active t1 falls back to most recently active t2.
        closed_t1 = sess.close_tab()
        assert closed_t1.ok
        assert closed_t1.data is not None
        assert closed_t1.data["closed_tab_id"] == "t1"
        assert closed_t1.data["active_tab_id"] == "t2"

        # Closing background t3 leaves t2 as the sole tab.
        closed_t3 = sess.close_tab("t3")
        assert closed_t3.ok
        assert closed_t3.data is not None
        assert closed_t3.data["remaining_count"] == 1

        # Option 1: closing the last remaining tab is rejected.
        last_close = sess.close_tab("t2")
        assert not last_close.ok
        assert last_close.error is not None
        assert last_close.error.code is ErrorCode.INVALID_REQUEST

        # Missing tab returns TAB_NOT_FOUND.
        missing = sess.switch_tab("t99")
        assert not missing.ok
        assert missing.error is not None
        assert missing.error.code is ErrorCode.TAB_NOT_FOUND

        assert (
            r_goto1.meta["connection_id"]
            == r_t2.meta["connection_id"]
            == switched.meta["connection_id"]
            == closed_t1.meta["connection_id"]
        )


class _StubCDPSession:
    def __init__(self) -> None:
        self.detached = False

    async def send(
        self,
        _method: str,
        _params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        return {}

    async def detach(self) -> None:
        self.detached = True


class _StubPage:
    def __init__(self, context: _StubContext, url: str = "about:blank") -> None:
        self._context = context
        self.url = url
        self._closed = False
        self.bring_to_front_count = 0

    async def title(self) -> str:
        return f"Title:{self.url}"

    async def goto(self, url: str) -> None:
        self.url = url

    async def bring_to_front(self) -> None:
        self.bring_to_front_count += 1

    async def close(self) -> None:
        self._closed = True
        if self in self._context.pages:
            self._context.pages.remove(self)

    def is_closed(self) -> bool:
        return self._closed


class _StubContext:
    def __init__(self) -> None:
        self.pages: list[_StubPage] = []
        self.cdp_sessions: list[_StubCDPSession] = []

    async def new_page(self) -> _StubPage:
        page = _StubPage(self)
        self.pages.append(page)
        return page

    async def new_cdp_session(self, _page: _StubPage) -> _StubCDPSession:
        cdp = _StubCDPSession()
        self.cdp_sessions.append(cdp)
        return cdp

    async def close(self) -> None:
        self.pages.clear()


def test_cloakbrowser_connection_tab_sync_focus_and_cdp_detach() -> None:
    """Verify CloakBrowserConnection handles external popups, focus, stable IDs, and detach."""
    ctx = _StubContext()
    conn = CloakBrowserConnection(
        ConnectionHandles(
            mode=SessionMode.LAUNCH_SHARED,
            browser_id="proc_test",
            context=ctx,
        )
    )

    async def exercise() -> None:
        await conn.goto("https://first.test")
        t2 = await conn.create_tab("https://second.test", activate=True)
        assert t2.tab_id == "t2"
        assert ctx.pages[1].bring_to_front_count == 1

        # Create background tab t3; t2 should be brought back to front.
        prev_focus = ctx.pages[1].bring_to_front_count
        t3 = await conn.create_tab("https://third.test", activate=False)
        assert t3.tab_id == "t3"
        assert t3.active is False
        assert ctx.pages[1].bring_to_front_count == prev_focus + 1

        # Simulate external target=_blank popup appended directly to context.pages.
        popup = _StubPage(ctx, url="https://popup.test")
        ctx.pages.append(popup)
        tabs = await conn.list_tabs()
        assert [tab.tab_id for tab in tabs] == ["t1", "t2", "t3", "t4"]

        # Switch to t4 and create a cached CDP session on it, then close t4 and verify detach.
        await conn.switch_tab("t4")
        await conn.send_cdp("Runtime.evaluate", {"expression": "1"})
        assert len(ctx.cdp_sessions) == 1
        assert ctx.cdp_sessions[0].detached is False

        closed = await conn.close_tab("t4")
        assert closed["closed_tab_id"] == "t4"
        assert ctx.cdp_sessions[0].detached is True

        # Stable IDs: t1, t2, t3 remain intact, and new tab becomes t5.
        t5 = await conn.create_tab("https://fifth.test")
        assert t5.tab_id == "t5"

        # Closing down to 1 tab works, then last tab raises InvalidRequestError.
        for tid in ("t5", "t3", "t2"):
            await conn.close_tab(tid)

        remaining = await conn.list_tabs()
        assert len(remaining) == 1
        assert remaining[0].tab_id == "t1"

        with pytest.raises(InvalidRequestError):
            await conn.close_tab("t1")

        with pytest.raises(TabNotFoundError):
            await conn.switch_tab("t404")

        await conn.close()

    asyncio.run(exercise())
