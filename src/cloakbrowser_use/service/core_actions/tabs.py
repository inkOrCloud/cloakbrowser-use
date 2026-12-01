# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core tab management actions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.service.core_actions.params import (
    optional_bool_param,
    optional_str_param,
    require_session,
    require_str_param,
)
from cloakbrowser_use.service.router import ActionSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext, ActionRouter


async def _handle_tab_list(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    tabs = await record.connection.list_tabs()
    return {
        "tabs": [tab.to_dict() for tab in tabs],
        "active_tab_id": record.connection.active_tab_id,
        "count": len(tabs),
        "browser_id": record.connection.browser_id,
        "connection_id": record.connection.connection_id,
    }


async def _handle_tab_create(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    url = optional_str_param(ctx.request.params, "url")
    activate = optional_bool_param(ctx.request.params, "activate", default=True)
    tab = await record.connection.create_tab(url, activate=activate)
    payload = tab.to_dict()
    payload["active_tab_id"] = record.connection.active_tab_id
    payload["browser_id"] = record.connection.browser_id
    payload["connection_id"] = record.connection.connection_id
    return payload


async def _handle_tab_switch(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    tab_id = require_str_param(ctx.request.params, "tab_id")
    tab = await record.connection.switch_tab(tab_id)
    payload = tab.to_dict()
    payload["browser_id"] = record.connection.browser_id
    payload["connection_id"] = record.connection.connection_id
    return payload


async def _handle_tab_close(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    tab_id = optional_str_param(ctx.request.params, "tab_id")
    result = await record.connection.close_tab(tab_id)
    result["browser_id"] = record.connection.browser_id
    result["connection_id"] = record.connection.connection_id
    return result


def register_tab_actions(router: ActionRouter) -> None:
    """Register tab list/create/switch/close actions."""
    specs = [
        ActionSpec(
            name="tab.list",
            handler=_handle_tab_list,
            requires_session=True,
            auto_create_session=True,
            description="List all open tabs in the session.",
        ),
        ActionSpec(
            name="tab.create",
            handler=_handle_tab_create,
            requires_session=True,
            auto_create_session=True,
            description="Open a new tab in the session.",
        ),
        ActionSpec(
            name="tab.switch",
            handler=_handle_tab_switch,
            requires_session=True,
            auto_create_session=True,
            description="Switch the active tab in the session.",
        ),
        ActionSpec(
            name="tab.close",
            handler=_handle_tab_close,
            requires_session=True,
            auto_create_session=True,
            description="Close a tab in the session (cannot close the last remaining tab).",
        ),
    ]
    for spec in specs:
        router.register(spec)
