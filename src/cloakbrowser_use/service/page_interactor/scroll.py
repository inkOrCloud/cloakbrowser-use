# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Scroll executor."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotFoundError,
)
from cloakbrowser_use.protocol.interaction import (
    ScrollDirection,
    ScrollOptions,
)
from cloakbrowser_use.service.page_inspector import collect_page_state
from cloakbrowser_use.service.page_interactor.cdp import _require_mouse, _resolve_ref_box
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _eval_expression,
    _finalize_action,
    _to_inspect_ctx,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        ElementTarget,
    )
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


async def _scroll_target_into_view(
    ctx: PageInteractContext,
    target: ElementTarget,
) -> dict[str, object]:
    if target.ref is not None:
        entry, box = await _resolve_ref_box(ctx, target.ref)
        return {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
            "x": box.cx,
            "y": box.cy,
        }

    selector = str(target.selector)
    doc_resp = await ctx.send_cdp("DOM.getDocument", {"depth": 0, "pierce": True})
    root = doc_resp.get("root")
    root_id = root.get("nodeId") if isinstance(root, dict) else None
    if isinstance(root_id, int):
        query_resp = await ctx.send_cdp(
            "DOM.querySelector",
            {"nodeId": root_id, "selector": selector},
        )
        node_id = query_resp.get("nodeId")
        if isinstance(node_id, int) and node_id > 0:
            await ctx.send_cdp("DOM.scrollIntoViewIfNeeded", {"nodeId": node_id})
            return {"selector": selector, "node_id": node_id}
    raise ElementNotFoundError(selector)


def _compute_scroll_deltas(options: ScrollOptions) -> tuple[float, float]:
    if options.delta_x is not None or options.delta_y is not None:
        return float(options.delta_x or 0.0), float(options.delta_y or 0.0)
    amount = float(options.amount)
    mapping = {
        ScrollDirection.DOWN: (0.0, amount),
        ScrollDirection.UP: (0.0, -amount),
        ScrollDirection.RIGHT: (amount, 0.0),
        ScrollDirection.LEFT: (-amount, 0.0),
    }
    if options.direction is not None:
        return mapping[options.direction]
    return (0.0, 0.0)


async def interact_page_scroll(
    ctx: PageInteractContext,
    options: ScrollOptions | None = None,
) -> dict[str, object]:
    """Scroll the page, a container element, or an element into view."""
    opts = options if options is not None else ScrollOptions()
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    has_delta = (
        opts.direction is not None
        or opts.delta_x is not None
        or opts.delta_y is not None
        or opts.to_top
        or opts.to_bottom
    )
    target_meta: dict[str, object] | None = None
    if opts.target is not None and not has_delta:
        target_meta = await _scroll_target_into_view(ctx, opts.target)
    elif opts.to_top:
        await _eval_expression(ctx, "() => { window.scrollTo(0, 0); return true; }")
    elif opts.to_bottom:
        await _eval_expression(
            ctx,
            "() => { window.scrollTo(0, document.documentElement.scrollHeight "
            "|| (document.body && document.body.scrollHeight) || 0); return true; }",
        )
    else:
        if opts.target is not None:
            target_meta = await _position_cursor_on_target(ctx, opts.target)
        dx, dy = _compute_scroll_deltas(opts)
        mouse = _require_mouse(ctx.page)
        await mouse.wheel(dx, dy)

    state = await collect_page_state(_to_inspect_ctx(ctx))
    extra: dict[str, object] = {"scroll": state.get("scroll")}
    if target_meta is not None:
        extra["target"] = target_meta
    if opts.direction is not None:
        extra["direction"] = opts.direction.value
    return await _finalize_action(ctx, "scroll", baseline, extra=extra)


async def _position_cursor_on_target(
    ctx: PageInteractContext,
    target: ElementTarget,
) -> dict[str, object]:
    mouse = _require_mouse(ctx.page)
    if target.ref is not None:
        entry, box = await _resolve_ref_box(ctx, target.ref)
        await mouse.move(box.cx, box.cy)
        return {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
            "x": box.cx,
            "y": box.cy,
        }
    if target.has_coordinates and target.x is not None and target.y is not None:
        await mouse.move(target.x, target.y)
        return {"x": target.x, "y": target.y}
    selector = str(target.selector)
    hover_fn = getattr(ctx.page, "hover", None)
    if callable(hover_fn):
        await hover_fn(selector)
    return {"selector": selector}
