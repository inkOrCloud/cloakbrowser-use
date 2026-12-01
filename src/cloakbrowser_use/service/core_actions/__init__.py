# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core built-in service actions for health checks, sessions, tabs, pages, and CDP."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.service.core_actions.cdp import register_cdp_actions
from cloakbrowser_use.service.core_actions.page_inspection import (
    register_page_inspection_actions,
)
from cloakbrowser_use.service.core_actions.page_interaction import (
    register_page_interaction_actions,
)
from cloakbrowser_use.service.core_actions.system import register_system_actions
from cloakbrowser_use.service.core_actions.tabs import register_tab_actions

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionRouter

__all__ = ["register_core_actions"]


def register_core_actions(router: ActionRouter) -> None:
    """Register all built-in system, session, tab, page, and CDP actions."""
    register_system_actions(router)
    register_tab_actions(router)
    register_page_inspection_actions(router)
    register_page_interaction_actions(router)
    register_cdp_actions(router)
