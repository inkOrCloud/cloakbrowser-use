# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core system and session lifecycle actions."""

from __future__ import annotations

import importlib.util
import platform
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID, SessionConfig
from cloakbrowser_use.protocol.session_info import SessionInfoOptions
from cloakbrowser_use.service.core_actions.params import optional_bool_param
from cloakbrowser_use.service.router import ActionSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext, ActionRouter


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
    include_tabs = optional_bool_param(ctx.request.params, "include_tabs", default=True)
    record = await ctx.session_manager.get_session(session_id)
    info = await record.build_info(SessionInfoOptions(include_tabs=include_tabs))
    return info.to_dict()


async def _handle_session_close(ctx: ActionContext) -> dict[str, object]:
    session_id = ctx.request.session_id or DEFAULT_SESSION_ID
    summary = await ctx.session_manager.close_session(session_id)
    return {"closed": True, "session": summary.to_dict()}


def register_system_actions(router: ActionRouter) -> None:
    """Register system health/info and session lifecycle actions."""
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
            description="Inspect runtime status, config, and tabs of an active browser session.",
        ),
        ActionSpec(
            name="session.close",
            handler=_handle_session_close,
            description="Close an active browser session and release its CDP connection.",
        ),
    ]
    for spec in specs:
        router.register(spec)
