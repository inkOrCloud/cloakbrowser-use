# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Browser driver abstraction and CloakBrowser single-CDP connection runtime."""

from __future__ import annotations

import importlib

from cloakbrowser_use.service.driver.connection import CloakBrowserConnection
from cloakbrowser_use.service.driver.handles import ConnectionHandles, _SharedBrowserEntry
from cloakbrowser_use.service.driver.imports import (
    _import_async_playwright,
    _import_cloakbrowser,
    _is_browser_alive,
    _maybe_patch_cdp_browser,
)
from cloakbrowser_use.service.driver.launcher import CloakBrowserDriver
from cloakbrowser_use.service.driver.protocols import (
    BrowserConnectionProtocol,
    BrowserDriverProtocol,
    BrowserProtocol,
    CDPSessionProtocol,
    ChromiumLauncherProtocol,
    ContextProtocol,
    PageProtocol,
    PlaywrightInstanceProtocol,
)
from cloakbrowser_use.service.driver.snapshot import ConnectionSnapshot, build_connection_snapshot

__all__ = [
    "BrowserConnectionProtocol",
    "BrowserDriverProtocol",
    "BrowserProtocol",
    "CDPSessionProtocol",
    "ChromiumLauncherProtocol",
    "CloakBrowserConnection",
    "CloakBrowserDriver",
    "ConnectionHandles",
    "ConnectionSnapshot",
    "ContextProtocol",
    "PageProtocol",
    "PlaywrightInstanceProtocol",
    "_SharedBrowserEntry",
    "_import_async_playwright",
    "_import_cloakbrowser",
    "_is_browser_alive",
    "_maybe_patch_cdp_browser",
    "build_connection_snapshot",
    "importlib",
]
