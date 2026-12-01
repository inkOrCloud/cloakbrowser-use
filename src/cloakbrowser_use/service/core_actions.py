# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core built-in service actions for health checks, sessions, tabs, pages, and CDP."""

from __future__ import annotations

import importlib.util
import platform
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError, SessionNotStartedError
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
from cloakbrowser_use.protocol.page import AxTreeOptions, DomSnapshotOptions
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID, SessionConfig
from cloakbrowser_use.service.router import ActionSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext, ActionRouter
    from cloakbrowser_use.service.session_manager import SessionRecord


def _require_session(ctx: ActionContext) -> SessionRecord:
    if ctx.session is None:
        target_name = "BrowserSession"
        raise SessionNotStartedError(target_name)
    return ctx.session


def _require_str_param(params: dict[str, object], key: str) -> str:
    value = params.get(key)
    if not isinstance(value, str) or not value:
        msg = f"Parameter '{key}' must be a non-empty string."
        raise InvalidRequestError(msg, details={"param": key})
    return value


def _optional_str_param(params: dict[str, object], key: str) -> str | None:
    value = params.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    msg = f"Parameter '{key}' must be a string or null."
    raise InvalidRequestError(msg, details={"param": key})


def _optional_bool_param(
    params: dict[str, object],
    key: str,
    *,
    default: bool,
) -> bool:
    value = params.get(key, default)
    if isinstance(value, bool):
        return value
    msg = f"Parameter '{key}' must be a boolean."
    raise InvalidRequestError(msg, details={"param": key})


def _optional_dict_param(params: dict[str, object], key: str) -> dict[str, object] | None:
    value = params.get(key)
    if value is None:
        return None
    if isinstance(value, dict) and all(isinstance(k, str) for k in value):
        return dict(value)
    msg = f"Parameter '{key}' must be an object or null."
    raise InvalidRequestError(msg, details={"param": key})


async def _handle_system_ping(ctx: ActionContext) -> dict[str, object]:
    return {
        "pong": True,
        "version": ctx.service.version,
        "session_count": ctx.session_manager.session_count,
    }


async def _handle_system_info(ctx: ActionContext) -> dict[str, object]:
    return {
        "name": "cloakbrowser-use",
        "version": ctx.service.version,
        "python_version": platform.python_version(),
        "cloakbrowser_installed": importlib.util.find_spec("cloakbrowser") is not None,
        "playwright_installed": importlib.util.find_spec("playwright") is not None,
        "session_count": ctx.session_manager.session_count,
        "actions": ctx.service.router.list_actions(),
    }


async def _handle_session_create(ctx: ActionContext) -> dict[str, object]:
    session_id = ctx.request.session_id or DEFAULT_SESSION_ID
    raw_config = ctx.request.params.get("config")
    if raw_config is None:
        config = SessionConfig.from_dict(ctx.request.params)
    elif isinstance(raw_config, dict):
        config = SessionConfig.from_dict(raw_config)
    else:
        msg = "Parameter 'config' must be an object."
        raise InvalidRequestError(msg, details={"param": "config"})
    record = await ctx.session_manager.create_session(session_id, config)
    summary = await record.to_summary(include_page=True)
    return summary.to_dict()


async def _handle_session_list(ctx: ActionContext) -> dict[str, object]:
    summaries = await ctx.session_manager.list_sessions()
    return {"sessions": [summary.to_dict() for summary in summaries]}


async def _handle_session_info(ctx: ActionContext) -> dict[str, object]:
    session_id = ctx.request.session_id or DEFAULT_SESSION_ID
    record = await ctx.session_manager.get_session(session_id)
    summary = await record.to_summary(include_page=True)
    return summary.to_dict()


async def _handle_session_close(ctx: ActionContext) -> dict[str, object]:
    session_id = ctx.request.session_id or DEFAULT_SESSION_ID
    summary = await ctx.session_manager.close_session(session_id)
    return {"closed": True, "session": summary.to_dict()}


async def _handle_tab_list(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    tabs = await record.connection.list_tabs()
    return {
        "tabs": [tab.to_dict() for tab in tabs],
        "active_tab_id": record.connection.active_tab_id,
        "count": len(tabs),
        "browser_id": record.connection.browser_id,
        "connection_id": record.connection.connection_id,
    }


async def _handle_tab_create(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    url = _optional_str_param(ctx.request.params, "url")
    activate = _optional_bool_param(ctx.request.params, "activate", default=True)
    tab = await record.connection.create_tab(url, activate=activate)
    payload = tab.to_dict()
    payload["active_tab_id"] = record.connection.active_tab_id
    payload["browser_id"] = record.connection.browser_id
    payload["connection_id"] = record.connection.connection_id
    return payload


async def _handle_tab_switch(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    tab_id = _require_str_param(ctx.request.params, "tab_id")
    tab = await record.connection.switch_tab(tab_id)
    payload = tab.to_dict()
    payload["browser_id"] = record.connection.browser_id
    payload["connection_id"] = record.connection.connection_id
    return payload


async def _handle_tab_close(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    tab_id = _optional_str_param(ctx.request.params, "tab_id")
    result = await record.connection.close_tab(tab_id)
    result["browser_id"] = record.connection.browser_id
    result["connection_id"] = record.connection.connection_id
    return result


async def _handle_page_goto(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    url = _require_str_param(ctx.request.params, "url")
    return await record.connection.goto(url)


async def _handle_page_info(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    return await record.connection.page_info()


async def _handle_page_state(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    return await record.connection.page_state()


async def _handle_page_dom(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = DomSnapshotOptions.from_dict(ctx.request.params)
    return await record.connection.page_dom(options)


async def _handle_page_axtree(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = AxTreeOptions.from_dict(ctx.request.params)
    return await record.connection.page_axtree(options)


async def _handle_page_click(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = ClickOptions.from_dict(ctx.request.params)
    return await record.connection.page_click(options)


async def _handle_page_hover(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = HoverOptions.from_dict(ctx.request.params)
    return await record.connection.page_hover(options)


async def _handle_page_scroll(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = ScrollOptions.from_dict(ctx.request.params)
    return await record.connection.page_scroll(options)


async def _handle_page_fill(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = FillOptions.from_dict(ctx.request.params)
    return await record.connection.page_fill(options)


async def _handle_page_type(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = TypeOptions.from_dict(ctx.request.params)
    return await record.connection.page_type(options)


async def _handle_page_press(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = PressOptions.from_dict(ctx.request.params)
    return await record.connection.page_press(options)


async def _handle_page_select(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = SelectOptions.from_dict(ctx.request.params)
    return await record.connection.page_select(options)


async def _handle_page_check(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = CheckOptions.from_dict(ctx.request.params)
    return await record.connection.page_check(options)


async def _handle_page_uncheck(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = CheckOptions.from_dict({**ctx.request.params, "checked": False})
    return await record.connection.page_uncheck(options)


async def _handle_page_back(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    return await record.connection.page_back()


async def _handle_page_forward(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    return await record.connection.page_forward()


async def _handle_page_reload(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    return await record.connection.page_reload()


async def _handle_page_wait(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = WaitOptions.from_dict(ctx.request.params)
    return await record.connection.page_wait(options)


async def _handle_page_screenshot(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = ScreenshotOptions.from_dict(ctx.request.params)
    return await record.connection.page_screenshot(options)


async def _handle_page_upload(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = UploadOptions.from_dict(ctx.request.params)
    return await record.connection.page_upload(options)


async def _handle_page_drag(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = DragOptions.from_dict(ctx.request.params)
    return await record.connection.page_drag(options)


async def _handle_page_dialog(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = DialogOptions.from_dict(ctx.request.params)
    return await record.connection.page_dialog(options)


async def _handle_page_eval(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    options = EvalOptions.from_dict(ctx.request.params)
    return await record.connection.page_eval(options)


async def _handle_cdp_send(ctx: ActionContext) -> dict[str, object]:
    record = _require_session(ctx)
    method = _require_str_param(ctx.request.params, "method")
    cdp_params = _optional_dict_param(ctx.request.params, "params")
    result = await record.connection.send_cdp(method, cdp_params)
    return {
        "method": method,
        "result": result,
        "tab_id": record.connection.active_tab_id,
        "browser_id": record.connection.browser_id,
        "connection_id": record.connection.connection_id,
    }


def register_core_actions(router: ActionRouter) -> None:
    """Register all built-in system, session, tab, page, and CDP actions."""
    specs = [
        ActionSpec(
            name="system.ping",
            handler=_handle_system_ping,
            description="Check service liveness and active session count.",
        ),
        ActionSpec(
            name="system.info",
            handler=_handle_system_info,
            description="Return runtime environment, dependency, and action metadata.",
        ),
        ActionSpec(
            name="session.create",
            handler=_handle_session_create,
            description="Create a new browser session bound to one persistent CDP connection.",
        ),
        ActionSpec(
            name="session.list",
            handler=_handle_session_list,
            description="List all active browser sessions.",
        ),
        ActionSpec(
            name="session.info",
            handler=_handle_session_info,
            description="Inspect a specific active browser session.",
        ),
        ActionSpec(
            name="session.close",
            handler=_handle_session_close,
            description="Close an active browser session and release its CDP connection.",
        ),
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
        ActionSpec(
            name="cdp.send",
            handler=_handle_cdp_send,
            requires_session=True,
            auto_create_session=True,
            description="Send a raw CDP command on the session's persistent CDP connection.",
        ),
    ]
    for spec in specs:
        router.register(spec)
