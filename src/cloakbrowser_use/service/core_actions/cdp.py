# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core raw CDP command action."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.service.core_actions.params import (
    optional_dict_param,
    require_session,
    require_str_param,
)
from cloakbrowser_use.service.router import ActionSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext, ActionRouter


async def _handle_cdp_send(ctx: ActionContext) -> dict[str, object]:
    record = require_session(ctx)
    method = require_str_param(ctx.request.params, "method")
    cdp_params = optional_dict_param(ctx.request.params, "params")
    result = await record.connection.send_cdp(method, cdp_params)
    return {
        "method": method,
        "result": result,
        "tab_id": record.connection.active_tab_id,
        "browser_id": record.connection.browser_id,
        "connection_id": record.connection.connection_id,
    }


def register_cdp_actions(router: ActionRouter) -> None:
    """Register the raw CDP send action."""
    specs = [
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
