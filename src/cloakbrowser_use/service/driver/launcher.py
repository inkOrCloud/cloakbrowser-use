# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CloakBrowser driver launching shared, isolated, and external CDP browsers."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from uuid import uuid4

from cloakbrowser_use.protocol.session import SessionMode
from cloakbrowser_use.service.driver.connection import CloakBrowserConnection
from cloakbrowser_use.service.driver.handles import ConnectionHandles, _SharedBrowserEntry
from cloakbrowser_use.service.driver.imports import (
    _import_async_playwright,
    _import_cloakbrowser,
    _is_browser_alive,
    _maybe_patch_cdp_browser,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.session import ProcessKey, SessionConfig
    from cloakbrowser_use.service.driver.protocols import (
        BrowserProtocol,
        PlaywrightInstanceProtocol,
    )


class CloakBrowserDriver:
    """BrowserDriver implementation supporting shared, isolated, and external CDP modes."""

    def __init__(self) -> None:
        """Initialize the driver with an empty shared Chromium process pool."""
        self._shared_browsers: dict[ProcessKey, _SharedBrowserEntry] = {}
        self._shared_lock = asyncio.Lock()

    async def connect(self, config: SessionConfig) -> CloakBrowserConnection:
        """Establish a single persistent CloakBrowser connection for a session."""
        config.validate()
        if config.mode is SessionMode.CDP:
            return await self._connect_over_cdp(config)
        if config.mode is SessionMode.LAUNCH_ISOLATED:
            return await self._launch_isolated(config)
        return await self._launch_shared(config)

    async def _get_or_launch_shared_browser(
        self,
        config: SessionConfig,
    ) -> _SharedBrowserEntry:
        cb = _import_cloakbrowser()
        key = config.process_key()
        async with self._shared_lock:
            existing = self._shared_browsers.get(key)
            if existing is not None and _is_browser_alive(existing.browser):
                return existing
            browser = await cb.launch_async(**config.to_process_launch_kwargs())
            entry = _SharedBrowserEntry(
                browser_id=f"proc_{uuid4().hex[:12]}",
                browser=browser,
            )
            self._shared_browsers[key] = entry
            return entry

    async def _launch_shared(self, config: SessionConfig) -> CloakBrowserConnection:
        entry = await self._get_or_launch_shared_browser(config)
        context = await entry.browser.new_context(**config.to_context_kwargs())
        return CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_SHARED,
                browser_id=entry.browser_id,
                context=context,
            )
        )

    async def _launch_isolated(self, config: SessionConfig) -> CloakBrowserConnection:
        cb = _import_cloakbrowser()
        browser_id = f"proc_{uuid4().hex[:12]}"
        if config.user_data_dir:
            context = await cb.launch_persistent_context_async(
                config.user_data_dir,
                **config.to_launch_kwargs(),
            )
            return CloakBrowserConnection(
                ConnectionHandles(
                    mode=SessionMode.LAUNCH_ISOLATED,
                    browser_id=browser_id,
                    context=context,
                )
            )

        browser = await cb.launch_async(**config.to_launch_kwargs())
        try:
            context = await browser.new_context(**config.to_context_kwargs())
        except Exception:
            await browser.close()
            raise
        return CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_ISOLATED,
                browser_id=browser_id,
                context=context,
                browser=browser,
            )
        )

    async def _connect_over_cdp(self, config: SessionConfig) -> CloakBrowserConnection:
        pw_module = _import_async_playwright()
        playwright: PlaywrightInstanceProtocol = await pw_module.async_playwright().start()
        try:
            browser = await playwright.chromium.connect_over_cdp(str(config.cdp_url))
            if config.humanize:
                await _maybe_patch_cdp_browser(browser)
            contexts = browser.contexts
            context = contexts[0] if contexts else await browser.new_context()
        except Exception:
            await playwright.stop()
            raise
        return CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.CDP,
                browser_id=f"ext_{uuid4().hex[:12]}",
                context=context,
                browser=browser,
                playwright=playwright,
            )
        )

    async def _close_browser(self, browser: BrowserProtocol) -> None:
        try:
            await browser.close()
        except (OSError, RuntimeError, TimeoutError):
            return

    async def shutdown(self) -> None:
        """Close all shared Chromium processes managed by this driver."""
        async with self._shared_lock:
            entries = list(self._shared_browsers.values())
            self._shared_browsers.clear()
        for entry in entries:
            await self._close_browser(entry.browser)
