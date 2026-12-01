# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fill, type, and press executors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotActionableError,
)
from cloakbrowser_use.service.page_interactor.cdp import _require_keyboard
from cloakbrowser_use.service.page_interactor.constants import _SELECT_ALL_KEY
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)
from cloakbrowser_use.service.page_interactor.errors import _run_selector_with_retry
from cloakbrowser_use.service.page_interactor.occlusion import _resolve_actionable_ref_box

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        ElementTarget,
        FillOptions,
        PressOptions,
        TypeOptions,
    )
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


async def _focus_ref_or_selector(
    ctx: PageInteractContext,
    target: ElementTarget,
    *,
    action: str,
    force: bool,
    timeout_ms: int,
) -> dict[str, object]:
    if target.ref is not None:
        entry, box = await _resolve_actionable_ref_box(
            ctx,
            target.ref,
            force=force,
            timeout_ms=timeout_ms,
        )
        mouse = getattr(ctx.page, "mouse", None)
        if mouse is not None:
            await mouse.click(box.cx, box.cy)
        else:
            await ctx.send_cdp("DOM.focus", {"backendNodeId": entry.backend_node_id})
        return {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
            "x": box.cx,
            "y": box.cy,
        }

    selector = str(target.selector)
    click_fn = getattr(ctx.page, "click", None)
    if not callable(click_fn):
        msg = f"Cannot focus selector '{selector}': page handle lacks click support."
        raise ElementNotActionableError(selector, reason=msg)
    await _run_selector_with_retry(
        action,
        selector,
        timeout_ms,
        lambda use_force: click_fn(selector, force=use_force, timeout=timeout_ms),
        force=force,
    )
    return {"selector": selector}


async def interact_page_fill(
    ctx: PageInteractContext,
    options: FillOptions,
) -> dict[str, object]:
    """Fill an input element identified by ref or selector."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target = options.target
    if target.selector is not None and options.clear:
        fill_fn = getattr(ctx.page, "fill", None)
        if not callable(fill_fn):
            msg = f"Cannot fill selector '{target.selector}': page handle lacks fill support."
            raise ElementNotActionableError(target.selector, reason=msg)
        selector = target.selector
        await _run_selector_with_retry(
            "fill",
            selector,
            options.timeout_ms,
            lambda use_force: fill_fn(
                selector,
                options.text,
                force=use_force,
                timeout=options.timeout_ms,
            ),
            force=options.force,
        )
        target_meta: dict[str, object] = {"selector": selector}
    else:
        target_meta = await _focus_ref_or_selector(
            ctx,
            target,
            action="fill",
            force=options.force,
            timeout_ms=options.timeout_ms,
        )
        keyboard = _require_keyboard(ctx.page)
        if options.clear:
            await keyboard.press(_SELECT_ALL_KEY)
            await keyboard.press("Backspace")
        await keyboard.type(options.text)

    if options.submit:
        keyboard = _require_keyboard(ctx.page)
        await keyboard.press("Enter")

    return await _finalize_action(
        ctx,
        "fill",
        baseline,
        extra={
            "target": target_meta,
            "text_length": len(options.text),
            "cleared": options.clear,
            "submitted": options.submit,
        },
    )


async def interact_page_type(
    ctx: PageInteractContext,
    options: TypeOptions,
) -> dict[str, object]:
    """Type text into an optional target element or currently focused element."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target_meta: dict[str, object] | None = None
    if options.target is not None:
        target_meta = await _focus_ref_or_selector(
            ctx,
            options.target,
            action="type",
            force=False,
            timeout_ms=options.timeout_ms,
        )

    keyboard = _require_keyboard(ctx.page)
    if options.clear:
        await keyboard.press(_SELECT_ALL_KEY)
        await keyboard.press("Backspace")
    if options.delay_ms is not None:
        await keyboard.type(options.text, delay=options.delay_ms)
    else:
        await keyboard.type(options.text)

    if options.submit:
        await keyboard.press("Enter")

    extra: dict[str, object] = {
        "text_length": len(options.text),
        "cleared": options.clear,
        "submitted": options.submit,
    }
    if target_meta is not None:
        extra["target"] = target_meta
    return await _finalize_action(ctx, "type", baseline, extra=extra)


async def interact_page_press(
    ctx: PageInteractContext,
    options: PressOptions,
) -> dict[str, object]:
    """Press a key or key shortcut optionally after focusing a target."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    extra: dict[str, object] = {"key": options.key}
    target = options.target
    if target is not None:
        if target.selector is not None:
            press_fn = getattr(ctx.page, "press", None)
            if callable(press_fn):
                selector = target.selector
                await _run_selector_with_retry(
                    "press",
                    selector,
                    options.timeout_ms,
                    lambda _force: press_fn(selector, options.key, timeout=options.timeout_ms),
                    force=False,
                )
                extra["target"] = {"selector": selector}
            else:
                extra["target"] = await _focus_ref_or_selector(
                    ctx,
                    target,
                    action="press",
                    force=False,
                    timeout_ms=options.timeout_ms,
                )
                await _require_keyboard(ctx.page).press(options.key)
        else:
            extra["target"] = await _focus_ref_or_selector(
                ctx,
                target,
                action="press",
                force=False,
                timeout_ms=options.timeout_ms,
            )
            await _require_keyboard(ctx.page).press(options.key)
    else:
        await _require_keyboard(ctx.page).press(options.key)

    return await _finalize_action(ctx, "press", baseline, extra=extra)
