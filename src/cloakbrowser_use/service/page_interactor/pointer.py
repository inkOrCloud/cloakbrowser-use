# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Click and hover executors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotActionableError,
)
from cloakbrowser_use.protocol.interaction import (
    MouseButton,
)
from cloakbrowser_use.service.page_interactor.cdp import (
    _require_keyboard,
    _require_mouse,
)
from cloakbrowser_use.service.page_interactor.constants import _DOUBLE_CLICK_COUNT
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)
from cloakbrowser_use.service.page_interactor.errors import _run_selector_with_retry
from cloakbrowser_use.service.page_interactor.occlusion import _resolve_actionable_ref_box

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        ClickOptions,
        HoverOptions,
    )
    from cloakbrowser_use.service.driver import PageProtocol
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


async def _mouse_click_at(
    page: PageProtocol,
    x: float,
    y: float,
    options: ClickOptions,
) -> None:
    mouse = _require_mouse(page)
    keyboard = _require_keyboard(page) if options.modifiers else None
    if keyboard is not None:
        for mod in options.modifiers:
            await keyboard.down(mod)
    try:
        if options.button is MouseButton.LEFT and options.click_count == 1:
            await mouse.click(x, y)
            return
        await mouse.move(x, y)
        down_fn = getattr(mouse, "down", None)
        up_fn = getattr(mouse, "up", None)
        if callable(down_fn) and callable(up_fn):
            for _ in range(options.click_count):
                await down_fn(button=options.button.value)
                await up_fn(button=options.button.value)
        else:
            await mouse.click(x, y, button=options.button.value, click_count=options.click_count)
    finally:
        if keyboard is not None:
            for mod in reversed(options.modifiers):
                await keyboard.up(mod)


async def _perform_selector_click(
    page: PageProtocol,
    selector: str,
    options: ClickOptions,
) -> None:
    dblclick_fn = getattr(page, "dblclick", None)
    click_fn = getattr(page, "click", None)
    if (
        options.click_count == _DOUBLE_CLICK_COUNT
        and options.button is MouseButton.LEFT
        and not options.modifiers
        and callable(dblclick_fn)
    ):
        await _run_selector_with_retry(
            "click",
            selector,
            options.timeout_ms,
            lambda use_force: dblclick_fn(selector, force=use_force, timeout=options.timeout_ms),
            force=options.force,
        )
        return

    if not callable(click_fn):
        msg = f"Cannot click selector '{selector}': page handle lacks click support."
        raise ElementNotActionableError(selector, reason=msg)
    await _run_selector_with_retry(
        "click",
        selector,
        options.timeout_ms,
        lambda use_force: click_fn(
            selector,
            button=options.button.value,
            click_count=options.click_count,
            modifiers=list(options.modifiers),
            force=use_force,
            timeout=options.timeout_ms,
        ),
        force=options.force,
    )


async def interact_page_click(
    ctx: PageInteractContext,
    options: ClickOptions,
) -> dict[str, object]:
    """Click an element ref, CSS selector, or viewport coordinates."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target = options.target
    if target.ref is not None:
        entry, box = await _resolve_actionable_ref_box(
            ctx,
            target.ref,
            force=options.force,
            timeout_ms=options.timeout_ms,
        )
        await _mouse_click_at(ctx.page, box.cx, box.cy, options)
        target_meta: dict[str, object] = {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
            "x": box.cx,
            "y": box.cy,
        }
    elif target.has_coordinates and target.x is not None and target.y is not None:
        await _mouse_click_at(ctx.page, target.x, target.y, options)
        target_meta = {"x": target.x, "y": target.y}
    else:
        selector = str(target.selector)
        await _perform_selector_click(ctx.page, selector, options)
        target_meta = {"selector": selector}

    return await _finalize_action(ctx, "click", baseline, extra={"target": target_meta})


async def interact_page_hover(
    ctx: PageInteractContext,
    options: HoverOptions,
) -> dict[str, object]:
    """Hover over an element ref, CSS selector, or viewport coordinates."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target = options.target
    if target.ref is not None:
        entry, box = await _resolve_actionable_ref_box(
            ctx,
            target.ref,
            force=options.force,
            timeout_ms=options.timeout_ms,
        )
        mouse = _require_mouse(ctx.page)
        await mouse.move(box.cx, box.cy)
        target_meta: dict[str, object] = {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
            "x": box.cx,
            "y": box.cy,
        }
    elif target.has_coordinates and target.x is not None and target.y is not None:
        mouse = _require_mouse(ctx.page)
        await mouse.move(target.x, target.y)
        target_meta = {"x": target.x, "y": target.y}
    else:
        selector = str(target.selector)
        hover_fn = getattr(ctx.page, "hover", None)
        if not callable(hover_fn):
            msg = f"Cannot hover selector '{selector}': page handle lacks hover support."
            raise ElementNotActionableError(selector, reason=msg)
        await _run_selector_with_retry(
            "hover",
            selector,
            options.timeout_ms,
            lambda use_force: hover_fn(selector, force=use_force, timeout=options.timeout_ms),
            force=options.force,
        )
        target_meta = {"selector": selector}

    return await _finalize_action(ctx, "hover", baseline, extra={"target": target_meta})
