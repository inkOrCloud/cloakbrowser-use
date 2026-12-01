# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake connection tab management."""

from __future__ import annotations

from tests.fakes.connection_pages import FakeConnectionPagesMixin
from tests.fakes.page import FakePage

from cloakbrowser_use.protocol.errors import (
    InvalidRequestError,
    TabNotFoundError,
)
from cloakbrowser_use.protocol.session import SessionMode, TabInfo


class FakeConnectionTabsMixin(FakeConnectionPagesMixin):
    """Fake tab list/create/switch/close and connection close."""

    async def list_tabs(self) -> list[TabInfo]:
        """Return ordered TabInfo snapshots for all fake tabs."""
        return [
            TabInfo(
                tab_id=tab_id,
                url=page.url,
                title=await page.title(),
                active=tab_id == self._active_tab_id,
                index=index,
            )
            for index, (tab_id, page) in enumerate(self._tabs.items())
        ]

    async def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
    ) -> TabInfo:
        """Create a new fake tab and optionally activate it."""
        prev_page = self._tabs.get(self._active_tab_id) if self._active_tab_id else None
        page = FakePage()
        tab_id = self._register_page(page)
        if url is not None:
            await page.goto(url)
        if activate or prev_page is None:
            self._set_active(tab_id)
            await page.bring_to_front()
        else:
            await prev_page.bring_to_front()
        index = list(self._tabs).index(tab_id)
        return TabInfo(
            tab_id=tab_id,
            url=page.url,
            title=await page.title(),
            active=tab_id == self._active_tab_id,
            index=index,
        )

    async def switch_tab(self, tab_id: str) -> TabInfo:
        """Switch active tab to tab_id."""
        if tab_id not in self._tabs:
            raise TabNotFoundError(tab_id)
        self._set_active(tab_id)
        page = self._tabs[tab_id]
        await page.bring_to_front()
        index = list(self._tabs).index(tab_id)
        return TabInfo(
            tab_id=tab_id,
            url=page.url,
            title=await page.title(),
            active=True,
            index=index,
        )

    async def close_tab(self, tab_id: str | None = None) -> dict[str, object]:
        """Close a fake tab while protecting the last tab."""
        if len(self._tabs) <= 1:
            msg = "Cannot close the last remaining tab in a session; use session.close instead."
            raise InvalidRequestError(msg, details={"tab_id": tab_id or self._active_tab_id})

        target_id = tab_id if tab_id is not None else self._active_tab_id
        if target_id is None or target_id not in self._tabs:
            raise TabNotFoundError(str(target_id))

        page = self._tabs.pop(target_id)
        self._ref_registry.clear_tab(target_id)
        self._dialog_manager.clear_tab(target_id)
        if target_id in self._tab_history:
            self._tab_history.remove(target_id)
        await page.close()

        if self._active_tab_id == target_id:
            next_id = next(
                (tid for tid in reversed(self._tab_history) if tid in self._tabs),
                next(iter(self._tabs)),
            )
            self._set_active(next_id)
            await self._tabs[next_id].bring_to_front()

        return {
            "closed_tab_id": target_id,
            "active_tab_id": self._active_tab_id,
            "remaining_count": len(self._tabs),
        }

    async def close(self) -> None:
        """Mark the fake connection as closed and clear all refs and dialog state."""
        self._ref_registry.clear_all()
        self._dialog_manager.clear_all()
        self.closed = True
        if self._mode is SessionMode.LAUNCH_ISOLATED:
            self.browser_closed = True
