# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared mutable state and CDP session helpers for a CloakBrowser connection."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from cloakbrowser_use.service.dialog_manager import DialogManager
from cloakbrowser_use.service.driver.imports import _is_browser_alive
from cloakbrowser_use.service.driver.snapshot import build_connection_snapshot
from cloakbrowser_use.service.element_refs import ElementRefRegistry

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.session import SessionMode
    from cloakbrowser_use.service.driver.handles import ConnectionHandles
    from cloakbrowser_use.service.driver.protocols import (
        BrowserProtocol,
        CDPSessionProtocol,
        ContextProtocol,
        PageProtocol,
        PlaywrightInstanceProtocol,
    )
    from cloakbrowser_use.service.driver.snapshot import ConnectionSnapshot


class ConnectionState:
    """Connection identity, tab bookkeeping state, and CDP session cleanup helpers."""

    def __init__(self, handles: ConnectionHandles) -> None:
        """Bind launched or CDP-attached handles into a single session connection."""
        self._connection_id = f"cdp_{uuid4().hex[:12]}"
        self._mode = handles.mode
        self._browser_id = handles.browser_id
        self._context: ContextProtocol | None = handles.context
        self._browser: BrowserProtocol | None = handles.browser
        self._playwright: PlaywrightInstanceProtocol | None = handles.playwright
        self._tabs: dict[str, PageProtocol] = {}
        self._page_to_tab: dict[int, str] = {}
        self._tab_history: list[str] = []
        self._active_tab_id: str | None = None
        self._next_tab_seq = 1
        self._cdp_sessions: dict[int, CDPSessionProtocol] = {}
        self._ref_registry = ElementRefRegistry()
        self._dialog_manager = DialogManager()

    @property
    def browser_id(self) -> str:
        """Return the identifier of the underlying Chromium browser process."""
        return self._browser_id

    @property
    def connection_id(self) -> str:
        """Return the unique identifier for this underlying CDP connection."""
        return self._connection_id

    @property
    def mode(self) -> SessionMode:
        """Return the connection mode."""
        return self._mode

    @property
    def active_tab_id(self) -> str | None:
        """Return the current active tab identifier, if initialized."""
        return self._active_tab_id

    def snapshot(self) -> ConnectionSnapshot:
        """Return cached connection liveness and tab status without browser I/O."""
        connected = self._context is not None and (
            self._browser is None or _is_browser_alive(self._browser)
        )
        return build_connection_snapshot(
            connected=connected,
            tabs=self._tabs,
            active_tab_id=self._active_tab_id,
            ref_registry=self._ref_registry,
            dialog_manager=self._dialog_manager,
        )

    def _require_context(self) -> ContextProtocol:
        if self._context is None:
            msg = "Connection is closed."
            raise RuntimeError(msg)
        return self._context

    async def _detach_one(self, cdp: CDPSessionProtocol) -> None:
        try:
            await cdp.detach()
        except (OSError, RuntimeError):
            return

    async def _detach_cdp_sessions(self) -> None:
        sessions = list(self._cdp_sessions.values())
        self._cdp_sessions.clear()
        for cdp in sessions:
            await self._detach_one(cdp)
