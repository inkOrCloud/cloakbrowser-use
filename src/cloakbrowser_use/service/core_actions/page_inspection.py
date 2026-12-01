# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core page navigation and inspection actions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.page import AxTreeOptions, DomSnapshotOptions
from cloakbrowser_use.service.core_actions.params import (
    require_session,
    require_str_param,
)
from cloakbrowser_use.service.router import ActionSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext, ActionRouter


async def _handle_page_goto(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    url = require_str_param(ctx.request.params, "url")
    return await record.connection.goto(url)


async def _handle_page_info(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    return await record.connection.page_info()


async def _handle_page_state(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    return await record.connection.page_state()


async def _handle_page_dom(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = DomSnapshotOptions.from_dict(ctx.request.params)
    return await record.connection.page_dom(options)


async def _handle_page_axtree(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = AxTreeOptions.from_dict(ctx.request.params)
    return await record.connection.page_axtree(options)


def register_page_inspection_actions(router: ActionRouter) -> None:
    """Register page goto/info/state/dom/axtree actions."""
    specs = [
        ActionSpec(
            name="page.goto",
            handler=_handle_page_goto,
            requires_session=True,
            auto_create_session=True,
            description="Navigate the session's active page to a URL.",
        ),
        ActionSpec(
            name="page.info",
            handler=_handle_page_info,
            requires_session=True,
            auto_create_session=True,
            description="Read the active page URL and title.",
        ),
        ActionSpec(
            name="page.state",
            handler=_handle_page_state,
            requires_session=True,
            auto_create_session=True,
            description="Read active page runtime state, viewport, scroll, frames, and focus.",
        ),
        ActionSpec(
            name="page.dom",
            handler=_handle_page_dom,
            requires_session=True,
            auto_create_session=True,
            description="Capture compact DOM tree, HTML, or cleaned text of the active page.",
        ),
        ActionSpec(
            name="page.axtree",
            handler=_handle_page_axtree,
            requires_session=True,
            auto_create_session=True,
            description="Capture and compact the accessibility tree of the active page.",
        ),
    ]
    for spec in specs:
        router.register(spec)
