# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""JavaScript dialog executor."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.interaction import (
    DialogOptions,
)
from cloakbrowser_use.service.dialog_manager import DialogManager
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)

if TYPE_CHECKING:
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


async def interact_page_dialog(
    ctx: PageInteractContext,
    options: DialogOptions | None = None,
) -> dict[str, object]:
    """Inspect, accept, dismiss, or arm handling for JavaScript dialogs."""
    opts = options if options is not None else DialogOptions()
    baseline = _capture_baseline(ctx)
    manager = ctx.dialog_manager if ctx.dialog_manager is not None else DialogManager()
    outcome = await manager.resolve_or_arm(ctx.tab_id, opts, ctx.send_cdp)
    return await _finalize_action(
        ctx,
        "dialog",
        baseline,
        extra={"dialog_action": opts.action.value, **outcome},
    )
