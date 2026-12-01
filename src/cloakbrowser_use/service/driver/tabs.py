# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tab registry, synchronization, and tab lifecycle operations."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError, TabNotFoundError
from cloakbrowser_use.protocol.session import TabInfo
from cloakbrowser_use.service.driver.state import ConnectionState

if TYPE_CHECKING:
    from cloakbrowser_use.service.driver.protocols import CDPSessionProtocol, PageProtocol


class TabsMixin(ConnectionState):
    """Tab registration, active-tab tracking, and tab list/create/switch/close."""

    def _register_page(self, page: PageProtocol) -> str:
        page_key = id(page)
        existing = self._page_to_tab.get(page_key)
        if existing is not None and existing in self._tabs:
            return existing
        tab_id = f"t{self._next_tab_seq}"
        self._next_tab_seq += 1
        self._tabs[tab_id] = page
        self._page_to_tab[page_key] = tab_id
        self._dialog_manager.attach_page(tab_id, page)
        if self._active_tab_id is not None:
            self._tab_history.insert(0, tab_id)
        else:
            self._tab_history.append(tab_id)
        return tab_id

    def _set_active_tab(self, tab_id: str) -> None:
        self._active_tab_id = tab_id
        if tab_id in self._tab_history:
            self._tab_history.remove(tab_id)
        self._tab_history.append(tab_id)

    def _prune_dead_tabs(self, live_page_ids: set[int]) -> list[CDPSessionProtocol]:
        dead_ids = [
            tid
            for tid, page in self._tabs.items()
            if page.is_closed() or id(page) not in live_page_ids
        ]
        stale_cdps: list[CDPSessionProtocol] = []
        for tid in dead_ids:
            dead_page = self._tabs.pop(tid)
            page_key = id(dead_page)
            self._page_to_tab.pop(page_key, None)
            self._ref_registry.clear_tab(tid)
            self._dialog_manager.clear_tab(tid)
            if tid in self._tab_history:
                self._tab_history.remove(tid)
            cdp = self._cdp_sessions.pop(page_key, None)
            if cdp is not None:
                stale_cdps.append(cdp)
        return stale_cdps

    async def _sync_tabs(self) -> list[tuple[str, PageProtocol]]:
        context = self._require_context()
        live_pages = [page for page in context.pages if not page.is_closed()]
        live_ids = {id(page) for page in live_pages}
        for cdp in self._prune_dead_tabs(live_ids):
            await self._detach_one(cdp)

        ordered = [(self._register_page(page), page) for page in live_pages]
        if not ordered:
            self._active_tab_id = None
        elif self._active_tab_id is None or self._active_tab_id not in self._tabs:
            fallback = next(
                (tid for tid in reversed(self._tab_history) if tid in self._tabs),
                ordered[-1][0],
            )
            self._set_active_tab(fallback)
        return ordered

    async def _ensure_active_tab(self) -> tuple[str, PageProtocol]:
        context = self._require_context()
        ordered = await self._sync_tabs()
        if ordered and self._active_tab_id is not None:
            return self._active_tab_id, self._tabs[self._active_tab_id]

        page = await context.new_page()
        tab_id = self._register_page(page)
        self._set_active_tab(tab_id)
        return tab_id, page

    async def _tab_info_for(
        self,
        tab_id: str,
        page: PageProtocol,
        index: int,
    ) -> TabInfo:
        return TabInfo(
            tab_id=tab_id,
            url=page.url,
            title=await page.title(),
            active=tab_id == self._active_tab_id,
            index=index,
        )

    async def active_page(self) -> PageProtocol:
        """Return the current active page, reusing existing pages before creating one."""
        _, page = await self._ensure_active_tab()
        return page

    async def list_tabs(self) -> list[TabInfo]:
        """List all live tabs in this session."""
        ordered = await self._sync_tabs()
        return [
            await self._tab_info_for(tab_id, page, index)
            for index, (tab_id, page) in enumerate(ordered)
        ]

    async def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
    ) -> TabInfo:
        """Create a new tab in the session, optionally navigating to url."""
        context = self._require_context()
        await self._sync_tabs()
        prev_page = self._tabs.get(self._active_tab_id) if self._active_tab_id else None

        page = await context.new_page()
        tab_id = self._register_page(page)
        if url is not None:
            await page.goto(url)

        if activate or prev_page is None or prev_page.is_closed():
            self._set_active_tab(tab_id)
            await page.bring_to_front()
        else:
            await prev_page.bring_to_front()

        ordered = await self._sync_tabs()
        index = next((idx for idx, (tid, _) in enumerate(ordered) if tid == tab_id), 0)
        return await self._tab_info_for(tab_id, page, index)

    async def switch_tab(self, tab_id: str) -> TabInfo:
        """Switch focus to the specified tab ID and bring it to front."""
        ordered = await self._sync_tabs()
        for index, (candidate_id, page) in enumerate(ordered):
            if candidate_id == tab_id:
                self._set_active_tab(tab_id)
                await page.bring_to_front()
                return await self._tab_info_for(tab_id, page, index)
        raise TabNotFoundError(tab_id)

    async def close_tab(self, tab_id: str | None = None) -> dict[str, object]:
        """Close the specified or active tab while protecting the last tab."""
        ordered = await self._sync_tabs()
        if len(ordered) <= 1:
            msg = "Cannot close the last remaining tab in a session; use session.close instead."
            raise InvalidRequestError(msg, details={"tab_id": tab_id or self._active_tab_id})

        target_id = tab_id if tab_id is not None else self._active_tab_id
        if target_id is None or target_id not in self._tabs:
            raise TabNotFoundError(str(target_id))

        page = self._tabs.pop(target_id)
        page_key = id(page)
        self._page_to_tab.pop(page_key, None)
        self._ref_registry.clear_tab(target_id)
        self._dialog_manager.clear_tab(target_id)
        if target_id in self._tab_history:
            self._tab_history.remove(target_id)

        cdp = self._cdp_sessions.pop(page_key, None)
        if cdp is not None:
            await self._detach_one(cdp)
        await page.close()

        if self._active_tab_id == target_id:
            next_id = next(
                (tid for tid in reversed(self._tab_history) if tid in self._tabs),
                next(iter(self._tabs)),
            )
            self._set_active_tab(next_id)
            await self._tabs[next_id].bring_to_front()

        return {
            "closed_tab_id": target_id,
            "active_tab_id": self._active_tab_id,
            "remaining_count": len(self._tabs),
        }
