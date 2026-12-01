# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake connection base: identity, page registry, and contexts."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from tests.fakes.page import FakePage

from cloakbrowser_use.protocol.errors import (
    ElementNotFoundError,
)
from cloakbrowser_use.service.dialog_manager import DialogManager
from cloakbrowser_use.service.driver.snapshot import build_connection_snapshot
from cloakbrowser_use.service.element_refs import ElementRefRegistry
from cloakbrowser_use.service.page_inspector import (
    PageInspectContext,
    collect_page_axtree,
    collect_page_dom,
    collect_page_state,
)
from cloakbrowser_use.service.page_interactor import (
    PageInteractContext,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.page import (
        AxTreeOptions,
        DomSnapshotOptions,
        ElementRefEntry,
    )
    from cloakbrowser_use.protocol.session import SessionConfig, SessionMode
    from cloakbrowser_use.service.driver.snapshot import ConnectionSnapshot


class FakeBrowserConnectionBase:
    """Fake persistent CDP connection supporting multi-tab state and page inspection."""

    def __init__(self, config: SessionConfig, *, browser_id: str) -> None:
        """Initialize a fake connection for the given SessionConfig."""
        self.config = config
        self._browser_id = browser_id
        self._connection_id = f"cdp_fake_{uuid4().hex[:8]}"
        self._mode = config.mode
        self._tabs: dict[str, FakePage] = {}
        self._pending_popups: list[FakePage] = []
        self._tab_history: list[str] = []
        self._active_tab_id: str | None = None
        self._next_tab_seq = 1
        self._ref_registry = ElementRefRegistry()
        self._dialog_manager = DialogManager()
        self.cdp_calls: list[tuple[str, dict[str, object] | None]] = []
        self.closed = False
        self.browser_closed = False
        self.disconnected = False

    @property
    def browser_id(self) -> str:
        """Return the fake browser process identifier."""
        return self._browser_id

    @property
    def connection_id(self) -> str:
        """Return the unique fake CDP connection identifier."""
        return self._connection_id

    @property
    def mode(self) -> SessionMode:
        """Return the configured session mode."""
        return self._mode

    @property
    def active_tab_id(self) -> str | None:
        """Return the active tab identifier, if initialized."""
        return self._active_tab_id

    def snapshot(self) -> ConnectionSnapshot:
        """Return cached fake connection liveness and tab status."""
        return build_connection_snapshot(
            connected=not self.closed and not self.disconnected,
            tabs=self._tabs,
            active_tab_id=self._active_tab_id,
            ref_registry=self._ref_registry,
            dialog_manager=self._dialog_manager,
        )

    def _register_page(self, page: FakePage) -> str:
        tab_id = f"t{self._next_tab_seq}"
        self._next_tab_seq += 1
        page.popup_spawner = self.spawn_popup_page
        self._tabs[tab_id] = page
        self._dialog_manager.attach_page(tab_id, page)
        if self._active_tab_id is not None:
            self._tab_history.insert(0, tab_id)
        else:
            self._tab_history.append(tab_id)
        return tab_id

    def spawn_popup_page(self, url: str = "https://popup.test") -> FakePage:
        """Append an untracked popup FakePage (not yet registered in _tabs)."""
        page = FakePage(url=url, title=f"Title for {url}")
        self._pending_popups.append(page)
        return page

    def _set_active(self, tab_id: str) -> None:
        self._active_tab_id = tab_id
        if tab_id in self._tab_history:
            self._tab_history.remove(tab_id)
        self._tab_history.append(tab_id)

    def _ensure_tab(self) -> tuple[str, FakePage]:
        if self._active_tab_id is not None and self._active_tab_id in self._tabs:
            return self._active_tab_id, self._tabs[self._active_tab_id]
        tab_id = self._register_page(FakePage())
        self._set_active(tab_id)
        return tab_id, self._tabs[tab_id]

    async def active_page(self) -> FakePage:
        """Return the active fake page, creating t1 if needed."""
        _, page = self._ensure_tab()
        return page

    def tab_page(self, tab_id: str) -> FakePage:
        """Return the FakePage registered for tab_id."""
        return self._tabs[tab_id]

    async def goto(self, url: str) -> dict[str, object]:
        """Navigate the active fake tab, clear its refs, and return metadata."""
        tab_id, page = self._ensure_tab()
        self._ref_registry.clear_tab(tab_id)
        await page.goto(url)
        return {
            "tab_id": tab_id,
            "url": page.url,
            "title": await page.title(),
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

    async def page_info(self) -> dict[str, object]:
        """Return the active fake tab URL, title, and identifiers."""
        tab_id, page = self._ensure_tab()
        return {
            "tab_id": tab_id,
            "url": page.url,
            "title": await page.title(),
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

    async def _dispatch_inspect_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        _, page = self._ensure_tab()
        self.cdp_calls.append((method, params))
        return page.inspect_cdp(method, params)

    async def _inspect_context(self) -> PageInspectContext:
        tab_id, page = self._ensure_tab()
        return PageInspectContext(
            tab_id=tab_id,
            page=page,
            send_cdp=self._dispatch_inspect_cdp,
            ref_registry=self._ref_registry,
            browser_id=self._browser_id,
            connection_id=self._connection_id,
        )

    async def page_state(self) -> dict[str, object]:
        """Collect synthetic page state for the active fake tab."""
        return await collect_page_state(await self._inspect_context())

    async def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
    ) -> dict[str, object]:
        """Collect synthetic DOM snapshot for the active fake tab."""
        return await collect_page_dom(await self._inspect_context(), options)

    async def page_axtree(
        self,
        options: AxTreeOptions | None = None,
    ) -> dict[str, object]:
        """Collect synthetic accessibility tree for the active fake tab."""
        return await collect_page_axtree(await self._inspect_context(), options)

    def resolve_ref(self, ref: str) -> ElementRefEntry:
        """Resolve an element ref from the active fake tab's latest snapshot."""
        if self._active_tab_id is None:
            raise ElementNotFoundError(ref)
        return self._ref_registry.resolve(self._active_tab_id, ref)

    def _snapshot_page_ids(self) -> set[int]:
        return {id(page) for page in self._tabs.values()}

    async def _sync_new_tabs(self, before_ids: set[int]) -> list[str]:
        new_tabs: list[str] = []
        while self._pending_popups:
            popup = self._pending_popups.pop(0)
            tab_id = self._register_page(popup)
            if id(popup) not in before_ids:
                new_tabs.append(tab_id)
        return new_tabs

    async def _interact_context(self) -> PageInteractContext:
        tab_id, page = self._ensure_tab()
        return PageInteractContext(
            tab_id=tab_id,
            page=page,
            send_cdp=self._dispatch_inspect_cdp,
            ref_registry=self._ref_registry,
            snapshot_page_ids=self._snapshot_page_ids,
            sync_new_tabs=self._sync_new_tabs,
            browser_id=self._browser_id,
            connection_id=self._connection_id,
            dialog_manager=self._dialog_manager,
        )
