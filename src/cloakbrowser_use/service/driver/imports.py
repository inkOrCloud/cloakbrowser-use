# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Lazy dependency imports and browser liveness helpers for the driver."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import CloakBrowserNotInstalledError

if TYPE_CHECKING:
    from types import ModuleType

    from cloakbrowser_use.service.driver.protocols import BrowserProtocol


def _import_cloakbrowser() -> ModuleType:
    try:
        return importlib.import_module("cloakbrowser")
    except ImportError as exc:
        pkg_name = "cloakbrowser"
        raise CloakBrowserNotInstalledError(pkg_name) from exc


def _import_async_playwright() -> ModuleType:
    try:
        return importlib.import_module("playwright.async_api")
    except ImportError as exc:
        pkg_name = "playwright"
        raise CloakBrowserNotInstalledError(pkg_name) from exc


async def _maybe_patch_cdp_browser(browser: BrowserProtocol) -> None:
    try:
        cb_human = importlib.import_module("cloakbrowser.human")
    except ImportError:
        return
    patch_browser_async = getattr(cb_human, "patch_browser_async", None)
    resolve_config = getattr(cb_human, "resolve_config", None)
    if callable(patch_browser_async) and callable(resolve_config):
        await patch_browser_async(browser, resolve_config("default"))


def _is_browser_alive(browser: BrowserProtocol) -> bool:
    is_connected = getattr(browser, "is_connected", None)
    if callable(is_connected):
        return bool(is_connected())
    return True
