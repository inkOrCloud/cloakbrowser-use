# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for CloakBrowserConnection page state fallback."""

from __future__ import annotations

import asyncio

from tests.page_inspection.inspection_helpers import (
    EXPECTED_FALLBACK_WIDTH,
)

from cloakbrowser_use.protocol import (
    SessionMode,
)
from cloakbrowser_use.service.driver import CloakBrowserConnection, ConnectionHandles


class _StubCDPSession:
    def __init__(self, *, fail_runtime: bool = False) -> None:
        self.fail_runtime = fail_runtime
        self.methods: list[str] = []

    async def send(
        self,
        method: str,
        _params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        self.methods.append(method)
        if method == "Runtime.evaluate" and self.fail_runtime:
            msg = "Restricted page"
            raise RuntimeError(msg)
        if method == "Runtime.evaluate":
            return {
                "result": {
                    "value": {
                        "ready_state": "interactive",
                        "visibility_state": "visible",
                        "has_focus": False,
                        "lang": "zh-CN",
                        "charset": "UTF-8",
                        "device_pixel_ratio": 1.5,
                        "inner_width": 1024,
                        "inner_height": 768,
                        "scroll_x": 0,
                        "scroll_y": 0,
                        "scroll_width": 1024,
                        "scroll_height": 768,
                        "active_element": None,
                    }
                }
            }
        return {}

    async def detach(self) -> None:
        return None


class _StubPageWithoutEvaluate:
    def __init__(self, context: _StubContext) -> None:
        self._context = context
        self.url = "https://stub.test"

    async def title(self) -> str:
        return "Stub"

    async def goto(self, url: str) -> None:
        self.url = url

    async def bring_to_front(self) -> None:
        return None

    async def close(self) -> None:
        if self in self._context.pages:
            self._context.pages.remove(self)

    def is_closed(self) -> bool:
        return False


class _StubContext:
    def __init__(self, cdp: _StubCDPSession) -> None:
        self._cdp = cdp
        self.pages: list[_StubPageWithoutEvaluate] = [_StubPageWithoutEvaluate(self)]

    async def new_page(self) -> _StubPageWithoutEvaluate:
        page = _StubPageWithoutEvaluate(self)
        self.pages.append(page)
        return page

    async def new_cdp_session(self, _page: _StubPageWithoutEvaluate) -> _StubCDPSession:
        return self._cdp

    async def close(self) -> None:
        self.pages.clear()


def test_cloakbrowser_connection_page_state_fallback_without_evaluate() -> None:
    """Verify CloakBrowserConnection falls back to Runtime.evaluate and degrades safely."""

    async def run() -> None:
        cdp_ok = _StubCDPSession(fail_runtime=False)
        conn_ok = CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_SHARED,
                browser_id="proc_stub",
                context=_StubContext(cdp_ok),
            )
        )
        state_ok = await conn_ok.page_state()
        assert state_ok["ready_state"] == "interactive"
        assert state_ok["viewport"]["width"] == EXPECTED_FALLBACK_WIDTH
        assert "Runtime.enable" not in cdp_ok.methods
        assert "Runtime.evaluate" in cdp_ok.methods

        cdp_fail = _StubCDPSession(fail_runtime=True)
        conn_fail = CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_SHARED,
                browser_id="proc_stub2",
                context=_StubContext(cdp_fail),
            )
        )
        state_fail = await conn_fail.page_state()
        assert state_fail["ready_state"] == "unknown"
        assert state_fail["viewport"]["width"] == 0

    asyncio.run(run())
