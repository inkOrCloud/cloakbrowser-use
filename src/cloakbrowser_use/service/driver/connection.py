# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CloakBrowser single-CDP connection composed from tab and page mixins."""

from __future__ import annotations

from cloakbrowser_use.protocol.session import SessionMode
from cloakbrowser_use.service.driver.pages import PagesMixin


class CloakBrowserConnection(PagesMixin):
    """Single persistent CloakBrowser connection shared across session operations."""

    async def close(self) -> None:
        """Close or detach browser resources according to connection mode."""
        await self._detach_cdp_sessions()
        self._ref_registry.clear_all()
        self._dialog_manager.clear_all()
        self._tabs.clear()
        self._page_to_tab.clear()
        self._tab_history.clear()
        self._active_tab_id = None

        if (
            self._mode in (SessionMode.LAUNCH_SHARED, SessionMode.LAUNCH_ISOLATED)
            and self._context is not None
        ):
            try:
                await self._context.close()
            finally:
                self._context = None
        else:
            self._context = None

        if self._browser is not None:
            if self._mode is not SessionMode.CDP:
                try:
                    await self._browser.close()
                finally:
                    self._browser = None
            else:
                self._browser = None

        if self._playwright is not None:
            try:
                await self._playwright.stop()
            finally:
                self._playwright = None
