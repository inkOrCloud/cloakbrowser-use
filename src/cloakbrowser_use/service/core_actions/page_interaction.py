# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core page interaction actions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.interaction import (
    CheckOptions,
    ClickOptions,
    DialogOptions,
    DragOptions,
    EvalOptions,
    FillOptions,
    HoverOptions,
    PressOptions,
    ScreenshotOptions,
    ScrollOptions,
    SelectOptions,
    TypeOptions,
    UploadOptions,
    WaitOptions,
)
from cloakbrowser_use.service.core_actions.params import (
    require_session,
)
from cloakbrowser_use.service.router import ActionSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext, ActionRouter


async def _handle_page_click(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = ClickOptions.from_dict(ctx.request.params)
    return await record.connection.page_click(options)


async def _handle_page_hover(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = HoverOptions.from_dict(ctx.request.params)
    return await record.connection.page_hover(options)


async def _handle_page_scroll(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = ScrollOptions.from_dict(ctx.request.params)
    return await record.connection.page_scroll(options)


async def _handle_page_fill(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = FillOptions.from_dict(ctx.request.params)
    return await record.connection.page_fill(options)


async def _handle_page_type(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = TypeOptions.from_dict(ctx.request.params)
    return await record.connection.page_type(options)


async def _handle_page_press(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = PressOptions.from_dict(ctx.request.params)
    return await record.connection.page_press(options)


async def _handle_page_select(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = SelectOptions.from_dict(ctx.request.params)
    return await record.connection.page_select(options)


async def _handle_page_check(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = CheckOptions.from_dict(ctx.request.params)
    return await record.connection.page_check(options)


async def _handle_page_uncheck(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = CheckOptions.from_dict({**ctx.request.params, "checked": False})
    return await record.connection.page_uncheck(options)


async def _handle_page_back(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    return await record.connection.page_back()


async def _handle_page_forward(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    return await record.connection.page_forward()


async def _handle_page_reload(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    return await record.connection.page_reload()


async def _handle_page_wait(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = WaitOptions.from_dict(ctx.request.params)
    return await record.connection.page_wait(options)


async def _handle_page_screenshot(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = ScreenshotOptions.from_dict(ctx.request.params)
    return await record.connection.page_screenshot(options)


async def _handle_page_upload(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = UploadOptions.from_dict(ctx.request.params)
    return await record.connection.page_upload(options)


async def _handle_page_drag(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = DragOptions.from_dict(ctx.request.params)
    return await record.connection.page_drag(options)


async def _handle_page_dialog(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = DialogOptions.from_dict(ctx.request.params)
    return await record.connection.page_dialog(options)


async def _handle_page_eval(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    options = EvalOptions.from_dict(ctx.request.params)
    return await record.connection.page_eval(options)


def register_page_interaction_actions(router: ActionRouter) -> None:
    """Register page click/type/wait/eval and related interaction actions."""
    specs = [
        ActionSpec(
            name="page.click",
            handler=_handle_page_click,
            requires_session=True,
            auto_create_session=True,
            description="Click an element ref, CSS selector, or viewport coordinates.",
        ),
        ActionSpec(
            name="page.hover",
            handler=_handle_page_hover,
            requires_session=True,
            auto_create_session=True,
            description="Hover over an element ref, CSS selector, or viewport coordinates.",
        ),
        ActionSpec(
            name="page.scroll",
            handler=_handle_page_scroll,
            requires_session=True,
            auto_create_session=True,
            description="Scroll the page, a container element, or an element into view.",
        ),
        ActionSpec(
            name="page.fill",
            handler=_handle_page_fill,
            requires_session=True,
            auto_create_session=True,
            description="Focus and fill an input element by ref or CSS selector.",
        ),
        ActionSpec(
            name="page.type",
            handler=_handle_page_type,
            requires_session=True,
            auto_create_session=True,
            description="Type text into an optional target or currently focused element.",
        ),
        ActionSpec(
            name="page.press",
            handler=_handle_page_press,
            requires_session=True,
            auto_create_session=True,
            description="Press a keyboard key or shortcut.",
        ),
        ActionSpec(
            name="page.select",
            handler=_handle_page_select,
            requires_session=True,
            auto_create_session=True,
            description="Select option(s) inside a <select> element.",
        ),
        ActionSpec(
            name="page.check",
            handler=_handle_page_check,
            requires_session=True,
            auto_create_session=True,
            description="Idempotently check a checkbox or radio input.",
        ),
        ActionSpec(
            name="page.uncheck",
            handler=_handle_page_uncheck,
            requires_session=True,
            auto_create_session=True,
            description="Idempotently uncheck a checkbox input.",
        ),
        ActionSpec(
            name="page.back",
            handler=_handle_page_back,
            requires_session=True,
            auto_create_session=True,
            description="Navigate back in browser history on the active tab.",
        ),
        ActionSpec(
            name="page.forward",
            handler=_handle_page_forward,
            requires_session=True,
            auto_create_session=True,
            description="Navigate forward in browser history on the active tab.",
        ),
        ActionSpec(
            name="page.reload",
            handler=_handle_page_reload,
            requires_session=True,
            auto_create_session=True,
            description="Reload the active page.",
        ),
        ActionSpec(
            name="page.wait",
            handler=_handle_page_wait,
            requires_session=True,
            auto_create_session=True,
            description="Wait for a duration, selector state, text, URL, or load state.",
        ),
        ActionSpec(
            name="page.screenshot",
            handler=_handle_page_screenshot,
            requires_session=True,
            auto_create_session=True,
            description="Capture a viewport, full-page, or element screenshot.",
        ),
        ActionSpec(
            name="page.upload",
            handler=_handle_page_upload,
            requires_session=True,
            auto_create_session=True,
            description="Attach one or more local files to a file input element.",
        ),
        ActionSpec(
            name="page.drag",
            handler=_handle_page_drag,
            requires_session=True,
            auto_create_session=True,
            description="Drag smoothly from a source target to a destination target.",
        ),
        ActionSpec(
            name="page.dialog",
            handler=_handle_page_dialog,
            requires_session=True,
            auto_create_session=True,
            description="Inspect, accept, dismiss, or arm handling for JavaScript dialogs.",
        ),
        ActionSpec(
            name="page.eval",
            handler=_handle_page_eval,
            requires_session=True,
            auto_create_session=True,
            description="Evaluate a JavaScript expression or function on the page or element.",
        ),
    ]
    for spec in specs:
        router.register(spec)
