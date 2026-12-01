# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Service-layer runtime, session management, CloakBrowser driver, and daemon."""

from __future__ import annotations

from cloakbrowser_use.service.core_actions import register_core_actions
from cloakbrowser_use.service.daemon import (
    DaemonServer,
    default_runtime_dir,
    default_socket_path,
    pid_path_for,
    probe_daemon,
    spawn_daemon_process,
)
from cloakbrowser_use.service.driver import (
    BrowserConnectionProtocol,
    BrowserDriverProtocol,
    CloakBrowserConnection,
    CloakBrowserDriver,
)
from cloakbrowser_use.service.element_refs import ElementRefRegistry, ElementRefSpec
from cloakbrowser_use.service.page_inspector import (
    PageInspectContext,
    collect_page_axtree,
    collect_page_dom,
    collect_page_state,
)
from cloakbrowser_use.service.router import ActionContext, ActionRouter, ActionSpec
from cloakbrowser_use.service.runtime import BrowserService
from cloakbrowser_use.service.session_manager import SessionManager, SessionRecord

__all__ = [
    "ActionContext",
    "ActionRouter",
    "ActionSpec",
    "BrowserConnectionProtocol",
    "BrowserDriverProtocol",
    "BrowserService",
    "CloakBrowserConnection",
    "CloakBrowserDriver",
    "DaemonServer",
    "ElementRefRegistry",
    "ElementRefSpec",
    "PageInspectContext",
    "SessionManager",
    "SessionRecord",
    "collect_page_axtree",
    "collect_page_dom",
    "collect_page_state",
    "default_runtime_dir",
    "default_socket_path",
    "pid_path_for",
    "probe_daemon",
    "register_core_actions",
    "spawn_daemon_process",
]
