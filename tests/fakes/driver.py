# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake browser driver modeling shared and isolated processes."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from tests.fakes.connection import FakeBrowserConnection

from cloakbrowser_use.protocol.session import SessionMode

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.session import ProcessKey, SessionConfig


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
