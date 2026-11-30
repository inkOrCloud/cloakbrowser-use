# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake browser driver and connection implementations for unit and daemon tests."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from cloakbrowser_use.protocol.errors import InvalidRequestError, TabNotFoundError
from cloakbrowser_use.protocol.session import SessionMode, TabInfo

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.session import ProcessKey, SessionConfig


class FakePage:
    """Minimal fake page tracking URL, title, focus count, and closed state."""

    def __init__(self, url: str = "about:blank", title: str = "") -> None:
        """Initialize a fake page."""
        self._url = url
        self._title = title
        self._closed = False
        self.bring_to_front_count = 0

    @property
    def url(self) -> str:
        """Return current page URL."""
        return self._url

    async def title(self) -> str:
        """Return current page title."""
        return self._title

    async def goto(self, url: str) -> object:
        """Update current URL and synthetic page title."""
        self._url = url
        self._title = f"Title for {url}"
        return None

    async def bring_to_front(self) -> None:
        """Record bringing this fake page to front."""
        self.bring_to_front_count += 1

    async def close(self) -> None:
        """Mark the fake page as closed."""
        self._closed = True

    def is_closed(self) -> bool:
        """Return whether the fake page is closed."""
        return self._closed


class FakeBrowserConnection:
    """Fake persistent CDP connection supporting multi-tab state on one connection ID."""

    def __init__(self, config: SessionConfig, *, browser_id: str) -> None:
        """Initialize a fake connection for the given SessionConfig."""
        self.config = config
        self._browser_id = browser_id
        self._connection_id = f"cdp_fake_{uuid4().hex[:8]}"
        self._mode = config.mode
        self._tabs: dict[str, FakePage] = {}
        self._tab_history: list[str] = []
        self._active_tab_id: str | None = None
        self._next_tab_seq = 1
        self.cdp_calls: list[tuple[str, dict[str, object] | None]] = []
        self.closed = False
        self.browser_closed = False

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

    def _register_page(self, page: FakePage) -> str:
        tab_id = f"t{self._next_tab_seq}"
        self._next_tab_seq += 1
        self._tabs[tab_id] = page
        if self._active_tab_id is not None:
            self._tab_history.insert(0, tab_id)
        else:
            self._tab_history.append(tab_id)
        return tab_id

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

    async def goto(self, url: str) -> dict[str, object]:
        """Navigate the active fake tab and return metadata."""
        tab_id, page = self._ensure_tab()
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

    async def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Record a CDP invocation and return a synthetic response payload."""
        self._ensure_tab()
        self.cdp_calls.append((method, params))
        return {
            "echo_method": method,
            "echo_params": params if params is not None else {},
            "tab_id": self._active_tab_id,
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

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
        """Mark the fake connection as closed."""
        self.closed = True
        if self._mode is SessionMode.LAUNCH_ISOLATED:
            self.browser_closed = True


class FakeBrowserDriver:
    """Fake BrowserDriver modeling shared vs isolated Chromium processes."""

    def __init__(self) -> None:
        """Initialize an empty list of created fake connections and shared pool."""
        self.connections: list[FakeBrowserConnection] = []
        self.shared_browsers: dict[ProcessKey, str] = {}
        self.launched_browser_ids: list[str] = []
        self.closed_shared_browsers: set[str] = set()
        self.shutdown_called = False

    async def connect(self, config: SessionConfig) -> FakeBrowserConnection:
        """Validate config and create a FakeBrowserConnection."""
        config.validate()
        if config.mode is SessionMode.LAUNCH_SHARED:
            key = config.process_key()
            browser_id = self.shared_browsers.get(key)
            if browser_id is None:
                browser_id = f"proc_shared_{uuid4().hex[:8]}"
                self.shared_browsers[key] = browser_id
                self.launched_browser_ids.append(browser_id)
        elif config.mode is SessionMode.LAUNCH_ISOLATED:
            browser_id = f"proc_iso_{uuid4().hex[:8]}"
            self.launched_browser_ids.append(browser_id)
        else:
            browser_id = f"ext_cdp_{uuid4().hex[:8]}"

        conn = FakeBrowserConnection(config, browser_id=browser_id)
        self.connections.append(conn)
        return conn

    async def shutdown(self) -> None:
        """Close all fake shared Chromium processes."""
        self.shutdown_called = True
        self.closed_shared_browsers.update(self.shared_browsers.values())
        self.shared_browsers.clear()
