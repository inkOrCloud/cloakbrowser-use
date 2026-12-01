# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Drag executor."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotActionableError,
)
from cloakbrowser_use.protocol.interaction import (
    MouseButton,
)
from cloakbrowser_use.service.page_interactor.cdp import (
    _box_for_cdp_target,
    _cdp_query_node_id,
    _require_mouse,
    _resolve_ref_box,
)
from cloakbrowser_use.service.page_interactor.constants import (
    _DRAG_STEP_DELAY_S,
    _PAGE_TARGET_LABEL,
)
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        DragOptions,
        ElementTarget,
    )
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


async def _resolve_drag_point(
    ctx: PageInteractContext,
    target: ElementTarget,
) -> tuple[float, float, dict[str, object]]:
    if target.ref is not None:
        entry, box = await _resolve_ref_box(ctx, target.ref)
        return (
            box.cx,
            box.cy,
            {"ref": entry.ref, "backend_node_id": entry.backend_node_id, "x": box.cx, "y": box.cy},
        )
    if target.has_coordinates and target.x is not None and target.y is not None:
        return target.x, target.y, {"x": target.x, "y": target.y}
    selector = str(target.selector)
    node_id = await _cdp_query_node_id(ctx, selector)
    box = await _box_for_cdp_target(ctx, selector, {"nodeId": node_id})
    return box.cx, box.cy, {"selector": selector, "x": box.cx, "y": box.cy}


async def interact_page_drag(
    ctx: PageInteractContext,
    options: DragOptions,
) -> dict[str, object]:
    """Drag with smooth pointer steps from a source target to a destination target."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    sx, sy, src_meta = await _resolve_drag_point(ctx, options.source)
    dx, dy, dst_meta = await _resolve_drag_point(ctx, options.target)
    mouse = _require_mouse(ctx.page)
    down_fn = getattr(mouse, "down", None)
    up_fn = getattr(mouse, "up", None)
    if not callable(down_fn) or not callable(up_fn):
        msg = "Active page mouse handle does not expose down/up primitives for drag."
        raise ElementNotActionableError(_PAGE_TARGET_LABEL, reason=msg)

    await mouse.move(sx, sy)
    await down_fn(button=MouseButton.LEFT.value)
    try:
        for step in range(1, options.steps + 1):
            ratio = step / options.steps
            await mouse.move(sx + ((dx - sx) * ratio), sy + ((dy - sy) * ratio))
            if step < options.steps:
                await asyncio.sleep(_DRAG_STEP_DELAY_S)
    finally:
        await up_fn(button=MouseButton.LEFT.value)

    return await _finalize_action(
        ctx,
        "drag",
        baseline,
        extra={"source": src_meta, "target": dst_meta, "steps": options.steps},
    )
