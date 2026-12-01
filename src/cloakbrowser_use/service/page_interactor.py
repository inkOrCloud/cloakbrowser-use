# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page interaction executors supporting element refs, CSS selectors, and coordinates."""

from __future__ import annotations

import asyncio
import base64
import binascii
import fnmatch
import importlib
import json
import sys
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ActionTimeoutError,
    ElementNotActionableError,
    ElementNotFoundError,
    EvalError,
    InvalidRequestError,
)
from cloakbrowser_use.protocol.interaction import (
    DialogOptions,
    LoadState,
    MouseButton,
    ScreenshotOptions,
    ScrollDirection,
    ScrollOptions,
    WaitState,
)
from cloakbrowser_use.service.dialog_manager import DialogManager
from cloakbrowser_use.service.page_inspector import PageInspectContext, collect_page_state

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from cloakbrowser_use.protocol.interaction import (
        CheckOptions,
        ClickOptions,
        DragOptions,
        ElementTarget,
        EvalOptions,
        FillOptions,
        HoverOptions,
        PressOptions,
        SelectOptions,
        TypeOptions,
        UploadOptions,
        WaitOptions,
    )
    from cloakbrowser_use.protocol.page import ElementRefEntry
    from cloakbrowser_use.service.driver import PageProtocol
    from cloakbrowser_use.service.element_refs import ElementRefRegistry
    from cloakbrowser_use.service.page_inspector import CDPSender

_STABILITY_RETRY_DELAY_S = 0.35
_DRAG_STEP_DELAY_S = 0.005
_POLL_INTERVAL_S = 0.05
_MS_PER_SECOND = 1000.0
_MIN_QUAD_COORDS = 8
_DOUBLE_CLICK_COUNT = 2
_SELECT_ALL_KEY = "Meta+a" if sys.platform == "darwin" else "Control+a"
_PAGE_TARGET_LABEL = "<page>"
_WAIT_ACTION_NAME = "wait"
_EVAL_ACTION_NAME = "eval"

_CHECK_STATE_JS = """function() {
  if (typeof this.checked === "boolean") {
    return {
      actionable: !this.disabled,
      checked: this.checked,
      tag: (this.tagName || "").toLowerCase(),
      type: (this.type || "").toLowerCase()
    };
  }
  const aria = this.getAttribute ? this.getAttribute("aria-checked") : null;
  if (aria === "true" || aria === "false") {
    return {
      actionable: this.getAttribute("aria-disabled") !== "true",
      checked: aria === "true",
      tag: (this.tagName || "").toLowerCase(),
      type: null
    };
  }
  return { actionable: false, checked: null, tag: (this.tagName || "").toLowerCase() };
}"""

_SELECT_OPTION_JS = """function(criteria) {
  if ((this.tagName || "").toUpperCase() !== "SELECT") {
    return { ok: false, reason: "Target element is not a <select> element." };
  }
  if (this.disabled) {
    return { ok: false, reason: "Target <select> element is disabled." };
  }
  const wantValues = new Set(criteria.values || []);
  const wantLabels = new Set(criteria.labels || []);
  const wantIndexes = new Set(criteria.indexes || []);
  const opts = Array.from(this.options || []);
  const matched = [];
  for (let i = 0; i < opts.length; i += 1) {
    const opt = opts[i];
    const hit = wantValues.has(opt.value) || wantLabels.has(opt.text) || wantIndexes.has(i);
    if (hit) {
      matched.push(opt);
    }
  }
  if (matched.length === 0) {
    return { ok: false, reason: "No matching <option> found in <select>." };
  }
  if (this.multiple) {
    for (const opt of opts) {
      opt.selected = matched.includes(opt);
    }
  } else {
    const chosen = matched[0];
    chosen.selected = true;
    this.value = chosen.value;
  }
  this.dispatchEvent(new Event("input", { bubbles: true }));
  this.dispatchEvent(new Event("change", { bubbles: true }));
  const selected = Array.from(this.selectedOptions || []).map((opt) => opt.value);
  return { ok: true, selected };
}"""

_CDP_ERRORS = (RuntimeError, OSError, ValueError)
_PAGE_ERRORS = (RuntimeError, OSError, TimeoutError, ValueError)


@lru_cache(maxsize=1)
def _page_action_error_types() -> tuple[type[BaseException], ...]:
    types: list[type[BaseException]] = [RuntimeError, OSError, TimeoutError, ValueError]
    try:
        pw_api = importlib.import_module("playwright.async_api")
    except ImportError:
        pw_api = None
    pw_err = getattr(pw_api, "Error", None)
    if isinstance(pw_err, type) and issubclass(pw_err, BaseException):
        types.append(pw_err)
    try:
        cb_human = importlib.import_module("cloakbrowser.human")
    except ImportError:
        cb_human = None
    cb_err = getattr(cb_human, "ActionabilityError", None)
    if isinstance(cb_err, type) and issubclass(cb_err, BaseException):
        types.append(cb_err)
    return tuple(types)


@dataclass(frozen=True)
class PageInteractContext:
    """Execution context passed to page interaction handlers."""

    tab_id: str
    page: PageProtocol
    send_cdp: CDPSender
    ref_registry: ElementRefRegistry
    snapshot_page_ids: Callable[[], set[int]]
    sync_new_tabs: Callable[[set[int]], Awaitable[list[str]]]
    browser_id: str
    connection_id: str
    dialog_manager: DialogManager | None = None


@dataclass(frozen=True)
class _ElementBox:
    x: float
    y: float
    cx: float
    cy: float
    width: float
    height: float


@dataclass(frozen=True)
class _ActionBaseline:
    before_url: str
    before_page_ids: set[int]


def _capture_baseline(ctx: PageInteractContext) -> _ActionBaseline:
    return _ActionBaseline(before_url=ctx.page.url, before_page_ids=ctx.snapshot_page_ids())


def _to_inspect_ctx(ctx: PageInteractContext) -> PageInspectContext:
    return PageInspectContext(
        tab_id=ctx.tab_id,
        page=ctx.page,
        send_cdp=ctx.send_cdp,
        ref_registry=ctx.ref_registry,
        browser_id=ctx.browser_id,
        connection_id=ctx.connection_id,
    )


def _translate_exception(
    target_label: str,
    exc: BaseException,
    *,
    action: str,
    timeout_ms: int,
) -> Exception:
    exc_name = type(exc).__name__
    if isinstance(exc, TimeoutError) or exc_name == "TimeoutError":
        return ActionTimeoutError(action, timeout_ms, reason=str(exc))
    if exc_name == "UnsupportedHumanizeSelectorError":
        msg = f"Unsupported selector '{target_label}': {exc}"
        return InvalidRequestError(msg, details={"target": target_label})
    if exc_name == "ElementNotAttachedError":
        return ElementNotFoundError(target_label, reason=str(exc), details={"stale": True})
    return ElementNotActionableError(target_label, reason=str(exc))


async def _run_selector_with_retry(
    action: str,
    target_label: str,
    timeout_ms: int,
    coro_factory: Callable[[bool], Awaitable[object]],
    *,
    force: bool,
) -> object:
    action_errors = _page_action_error_types()
    try:
        return await coro_factory(force)
    except action_errors as exc:
        if type(exc).__name__ == "ElementNotStableError":
            await asyncio.sleep(_STABILITY_RETRY_DELAY_S)
            try:
                return await coro_factory(force)
            except action_errors as retry_exc:
                if type(retry_exc).__name__ == "ElementNotStableError" and force:
                    force_retry = True
                    return await coro_factory(force_retry)
                raise _translate_exception(
                    target_label,
                    retry_exc,
                    action=action,
                    timeout_ms=timeout_ms,
                ) from retry_exc
        if isinstance(exc, InvalidRequestError):
            raise
        raise _translate_exception(
            target_label,
            exc,
            action=action,
            timeout_ms=timeout_ms,
        ) from exc


def _box_from_flat_coords(coords: object) -> _ElementBox | None:
    if not isinstance(coords, list) or len(coords) < _MIN_QUAD_COORDS:
        return None
    nums = [float(val) for val in coords[:_MIN_QUAD_COORDS] if isinstance(val, (int, float))]
    if len(nums) < _MIN_QUAD_COORDS:
        return None
    xs = nums[0::2]
    ys = nums[1::2]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    return _ElementBox(
        x=min_x,
        y=min_y,
        cx=(min_x + max_x) / 2.0,
        cy=(min_y + max_y) / 2.0,
        width=max_x - min_x,
        height=max_y - min_y,
    )


async def _resolve_ref_box(
    ctx: PageInteractContext,
    ref: str,
) -> tuple[ElementRefEntry, _ElementBox]:
    entry = ctx.ref_registry.resolve(ctx.tab_id, ref)
    params: dict[str, object] = {"backendNodeId": entry.backend_node_id}
    try:
        await ctx.send_cdp("DOM.scrollIntoViewIfNeeded", params)
    except _CDP_ERRORS as exc:
        raise ElementNotFoundError(
            ref,
            reason=(
                f"Element ref '{ref}' is stale or detached; refresh with page.axtree or page.dom."
            ),
            details={
                "tab_id": ctx.tab_id,
                "backend_node_id": entry.backend_node_id,
                "stale": True,
            },
        ) from exc

    box: _ElementBox | None = None
    try:
        quad_resp = await ctx.send_cdp("DOM.getContentQuads", params)
        quads = quad_resp.get("quads")
        if isinstance(quads, list) and quads:
            box = _box_from_flat_coords(quads[0])
    except _CDP_ERRORS:
        box = None

    if box is None:
        try:
            model_resp = await ctx.send_cdp("DOM.getBoxModel", params)
            model = model_resp.get("model")
            if isinstance(model, dict):
                box = _box_from_flat_coords(model.get("content") or model.get("border"))
        except _CDP_ERRORS as exc:
            raise ElementNotFoundError(
                ref,
                reason=f"Element ref '{ref}' could not be located in layout; refresh refs.",
                details={
                    "tab_id": ctx.tab_id,
                    "backend_node_id": entry.backend_node_id,
                    "stale": True,
                },
            ) from exc

    if box is None or box.width <= 0 or box.height <= 0:
        raise ElementNotActionableError(
            ref,
            reason=f"Element ref '{ref}' has zero visible area and cannot be interacted with.",
            details={"tab_id": ctx.tab_id, "backend_node_id": entry.backend_node_id},
        )
    return entry, box


async def _call_on_backend_node(
    ctx: PageInteractContext,
    ref: str,
    backend_node_id: int,
    function_declaration: str,
    arguments: list[object] | None = None,
) -> object:
    try:
        resolved = await ctx.send_cdp("DOM.resolveNode", {"backendNodeId": backend_node_id})
    except _CDP_ERRORS as exc:
        raise ElementNotFoundError(
            ref,
            reason=f"Element ref '{ref}' is stale or detached; refresh refs.",
            details={"tab_id": ctx.tab_id, "backend_node_id": backend_node_id, "stale": True},
        ) from exc

    obj = resolved.get("object")
    object_id = obj.get("objectId") if isinstance(obj, dict) else None
    if not isinstance(object_id, str) or not object_id:
        raise ElementNotFoundError(
            ref,
            reason=f"Element ref '{ref}' could not be resolved to a DOM object.",
            details={"tab_id": ctx.tab_id, "backend_node_id": backend_node_id, "stale": True},
        )

    cdp_args = [{"value": arg} for arg in (arguments or [])]
    resp = await ctx.send_cdp(
        "Runtime.callFunctionOn",
        {
            "objectId": object_id,
            "functionDeclaration": function_declaration,
            "arguments": cdp_args,
            "returnByValue": True,
        },
    )
    if resp.get("exceptionDetails") is not None:
        raise ElementNotActionableError(
            ref,
            reason=f"DOM script evaluation failed for element ref '{ref}'.",
            details={"backend_node_id": backend_node_id},
        )
    result = resp.get("result")
    return result.get("value") if isinstance(result, dict) else None


def _require_mouse(page: PageProtocol) -> object:
    mouse = getattr(page, "mouse", None)
    if mouse is None:
        msg = "Active page handle does not expose mouse primitives."
        raise ElementNotActionableError(_PAGE_TARGET_LABEL, reason=msg)
    return mouse


def _require_keyboard(page: PageProtocol) -> object:
    keyboard = getattr(page, "keyboard", None)
    if keyboard is None:
        msg = "Active page handle does not expose keyboard primitives."
        raise ElementNotActionableError(_PAGE_TARGET_LABEL, reason=msg)
    return keyboard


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


async def _finalize_action(
    ctx: PageInteractContext,
    action: str,
    baseline: _ActionBaseline,
    *,
    extra: dict[str, object] | None = None,
    force_invalidate: bool = False,
) -> dict[str, object]:
    after_url = ctx.page.url
    url_changed = after_url != baseline.before_url
    new_tabs = await ctx.sync_new_tabs(baseline.before_page_ids)
    refs_invalidated = False
    if url_changed or force_invalidate:
        ctx.ref_registry.clear_tab(ctx.tab_id)
        refs_invalidated = True

    payload: dict[str, object] = {
        "action": action,
        "tab_id": ctx.tab_id,
        "url": after_url,
        "title": await ctx.page.title(),
        "url_changed": url_changed,
        "new_tabs": new_tabs,
        "refs_invalidated": refs_invalidated,
        "browser_id": ctx.browser_id,
        "connection_id": ctx.connection_id,
    }
    if extra is not None:
        payload.update(extra)
    return payload


async def _eval_expression(ctx: PageInteractContext, expression: str) -> object:
    evaluate = getattr(ctx.page, "evaluate", None)
    if callable(evaluate):
        try:
            return await evaluate(expression)
        except _PAGE_ERRORS:
            return None

    resp = await ctx.send_cdp(
        "Runtime.evaluate",
        {"expression": expression, "returnByValue": True},
    )
    result = resp.get("result")
    return result.get("value") if isinstance(result, dict) else None


async def _focus_ref_or_selector(
    ctx: PageInteractContext,
    target: ElementTarget,
    *,
    action: str,
    force: bool,
    timeout_ms: int,
) -> dict[str, object]:
    if target.ref is not None:
        entry, box = await _resolve_ref_box(ctx, target.ref)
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
        entry, box = await _resolve_ref_box(ctx, target.ref)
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
        entry, box = await _resolve_ref_box(ctx, target.ref)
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


async def interact_page_select(
    ctx: PageInteractContext,
    options: SelectOptions,
) -> dict[str, object]:
    """Select option(s) inside a <select> element by value, label, or index."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target = options.target
    if target.ref is not None:
        entry, _ = await _resolve_ref_box(ctx, target.ref)
        raw = await _call_on_backend_node(
            ctx,
            target.ref,
            entry.backend_node_id,
            _SELECT_OPTION_JS,
            [
                {
                    "values": list(options.values),
                    "labels": list(options.labels),
                    "indexes": list(options.indexes),
                }
            ],
        )
        if not isinstance(raw, dict) or raw.get("ok") is not True:
            reason = raw.get("reason") if isinstance(raw, dict) else None
            raise ElementNotActionableError(
                target.ref,
                reason=str(reason) if reason else "Failed to select option on element.",
            )
        selected_raw = raw.get("selected", [])
        selected = [str(item) for item in selected_raw] if isinstance(selected_raw, list) else []
        target_meta: dict[str, object] = {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
        }
    else:
        selector = str(target.selector)
        select_fn = getattr(ctx.page, "select_option", None)
        if not callable(select_fn):
            msg = f"Cannot select option on '{selector}': page handle lacks select_option."
            raise ElementNotActionableError(selector, reason=msg)
        kwargs: dict[str, object] = {"timeout": options.timeout_ms}
        if options.labels:
            kwargs["label"] = list(options.labels)
        if options.indexes:
            kwargs["index"] = list(options.indexes)
        value_arg: list[str] | None = list(options.values) if options.values else None
        raw_selected = await _run_selector_with_retry(
            "select",
            selector,
            options.timeout_ms,
            lambda _force: select_fn(selector, value_arg, **kwargs),
            force=False,
        )
        selected = [str(item) for item in raw_selected] if isinstance(raw_selected, list) else []
        target_meta = {"selector": selector}

    return await _finalize_action(
        ctx,
        "select",
        baseline,
        extra={"target": target_meta, "selected": selected},
    )


async def interact_page_check(
    ctx: PageInteractContext,
    options: CheckOptions,
) -> dict[str, object]:
    """Idempotently check or uncheck a checkbox or radio input."""
    action = "check" if options.checked else "uncheck"
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target = options.target
    if target.ref is not None:
        target_meta, actual_checked, changed = await _check_by_ref(ctx, target.ref, options)
    else:
        selector = str(target.selector)
        target_meta, actual_checked, changed = await _check_by_selector(
            ctx,
            selector,
            options,
            action=action,
        )

    return await _finalize_action(
        ctx,
        action,
        baseline,
        extra={
            "target": target_meta,
            "checked": actual_checked,
            "changed": changed,
        },
    )


async def _check_by_ref(
    ctx: PageInteractContext,
    ref: str,
    options: CheckOptions,
) -> tuple[dict[str, object], bool, bool]:
    entry, box = await _resolve_ref_box(ctx, ref)
    state = await _call_on_backend_node(ctx, ref, entry.backend_node_id, _CHECK_STATE_JS)
    if not isinstance(state, dict) or state.get("checked") is None:
        raise ElementNotActionableError(ref, reason=f"Element ref '{ref}' is not checkable.")
    if not options.force and state.get("actionable") is False:
        raise ElementNotActionableError(ref, reason=f"Element ref '{ref}' is disabled.")

    was_checked = bool(state["checked"])
    changed = False
    actual = was_checked
    if was_checked != options.checked:
        mouse = _require_mouse(ctx.page)
        await mouse.click(box.cx, box.cy)
        changed = True
        after_state = await _call_on_backend_node(ctx, ref, entry.backend_node_id, _CHECK_STATE_JS)
        if isinstance(after_state, dict) and isinstance(after_state.get("checked"), bool):
            actual = after_state["checked"]
        else:
            actual = options.checked

    meta: dict[str, object] = {
        "ref": entry.ref,
        "backend_node_id": entry.backend_node_id,
        "x": box.cx,
        "y": box.cy,
    }
    return meta, actual, changed


async def _check_by_selector(
    ctx: PageInteractContext,
    selector: str,
    options: CheckOptions,
    *,
    action: str,
) -> tuple[dict[str, object], bool, bool]:
    fn_name = "check" if options.checked else "uncheck"
    action_fn = getattr(ctx.page, fn_name, None)
    if not callable(action_fn):
        msg = f"Cannot {action} selector '{selector}': page handle lacks {fn_name}."
        raise ElementNotActionableError(selector, reason=msg)

    before_checked: object = None
    is_checked_fn = getattr(ctx.page, "is_checked", None)
    if callable(is_checked_fn):
        try:
            before_checked = await is_checked_fn(selector, timeout=options.timeout_ms)
        except _PAGE_ERRORS:
            before_checked = None

    await _run_selector_with_retry(
        action,
        selector,
        options.timeout_ms,
        lambda use_force: action_fn(selector, force=use_force, timeout=options.timeout_ms),
        force=options.force,
    )
    changed = before_checked != options.checked if isinstance(before_checked, bool) else True
    return {"selector": selector}, options.checked, changed


async def _cdp_history_step(ctx: PageInteractContext, *, delta: int) -> bool:
    history = await ctx.send_cdp("Page.getNavigationHistory", {})
    current_idx = history.get("currentIndex")
    entries = history.get("entries")
    if not isinstance(current_idx, int) or not isinstance(entries, list):
        return False
    target_idx = current_idx + delta
    if target_idx < 0 or target_idx >= len(entries):
        return False
    target_entry = entries[target_idx]
    entry_id = target_entry.get("id") if isinstance(target_entry, dict) else None
    if not isinstance(entry_id, int):
        return False
    await ctx.send_cdp("Page.navigateToHistoryEntry", {"entryId": entry_id})
    return True


async def interact_page_back(ctx: PageInteractContext) -> dict[str, object]:
    """Navigate back in browser history and clear active-tab refs."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    go_back_fn = getattr(ctx.page, "go_back", None)
    if callable(go_back_fn):
        navigated = (await go_back_fn()) is not None
    else:
        navigated = await _cdp_history_step(ctx, delta=-1)

    return await _finalize_action(
        ctx,
        "back",
        baseline,
        extra={"navigated": navigated},
        force_invalidate=True,
    )


async def interact_page_forward(ctx: PageInteractContext) -> dict[str, object]:
    """Navigate forward in browser history and clear active-tab refs."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    go_forward_fn = getattr(ctx.page, "go_forward", None)
    if callable(go_forward_fn):
        navigated = (await go_forward_fn()) is not None
    else:
        navigated = await _cdp_history_step(ctx, delta=1)

    return await _finalize_action(
        ctx,
        "forward",
        baseline,
        extra={"navigated": navigated},
        force_invalidate=True,
    )


async def interact_page_reload(ctx: PageInteractContext) -> dict[str, object]:
    """Reload the active page and clear active-tab refs."""
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    reload_fn = getattr(ctx.page, "reload", None)
    if callable(reload_fn):
        await reload_fn()
    else:
        await ctx.send_cdp("Page.reload", {})

    return await _finalize_action(
        ctx,
        "reload",
        baseline,
        extra={"navigated": True},
        force_invalidate=True,
    )


def _remaining_ms(deadline: float) -> int:
    return max(1, int((deadline - time.monotonic()) * _MS_PER_SECOND))


async def _wait_for_selector(
    ctx: PageInteractContext,
    options: WaitOptions,
    deadline: float,
) -> None:
    selector = str(options.selector)
    wait_fn = getattr(ctx.page, "wait_for_selector", None)
    if callable(wait_fn):
        try:
            await wait_fn(
                selector,
                state=options.state.value,
                timeout=_remaining_ms(deadline),
            )
        except _page_action_error_types() as exc:
            raise _translate_exception(
                selector,
                exc,
                action=_WAIT_ACTION_NAME,
                timeout_ms=options.timeout_ms,
            ) from exc
        return

    expect_present = options.state in (WaitState.VISIBLE, WaitState.ATTACHED)
    while time.monotonic() < deadline:
        doc = await ctx.send_cdp("DOM.getDocument", {"depth": 0, "pierce": True})
        root = doc.get("root")
        root_id = root.get("nodeId") if isinstance(root, dict) else None
        found = False
        if isinstance(root_id, int):
            res = await ctx.send_cdp("DOM.querySelector", {"nodeId": root_id, "selector": selector})
            node_id = res.get("nodeId")
            found = isinstance(node_id, int) and node_id > 0
        if found is expect_present:
            return
        await asyncio.sleep(_POLL_INTERVAL_S)
    raise ActionTimeoutError(
        _WAIT_ACTION_NAME,
        options.timeout_ms,
        reason=f"Timed out waiting for selector '{selector}' ({options.state.value}).",
    )


async def _wait_for_load_state(
    ctx: PageInteractContext,
    options: WaitOptions,
    deadline: float,
) -> None:
    load_state = options.load_state
    if load_state is None:
        return
    load_fn = getattr(ctx.page, "wait_for_load_state", None)
    if callable(load_fn):
        try:
            await load_fn(load_state.value, timeout=_remaining_ms(deadline))
        except _page_action_error_types() as exc:
            raise _translate_exception(
                load_state.value,
                exc,
                action=_WAIT_ACTION_NAME,
                timeout_ms=options.timeout_ms,
            ) from exc
        return

    wanted = {"interactive", "complete"}
    if load_state in (LoadState.LOAD, LoadState.NETWORKIDLE):
        wanted = {"complete"}
    while time.monotonic() < deadline:
        ready = await _eval_expression(ctx, "() => document.readyState")
        if ready in wanted:
            return
        await asyncio.sleep(_POLL_INTERVAL_S)
    raise ActionTimeoutError(
        _WAIT_ACTION_NAME,
        options.timeout_ms,
        reason=f"Timed out waiting for load_state '{load_state.value}'.",
    )


async def _wait_for_text(
    ctx: PageInteractContext,
    text: str,
    timeout_ms: int,
    deadline: float,
) -> None:
    while time.monotonic() < deadline:
        body_text = await _eval_expression(
            ctx,
            "() => (document.body && document.body.innerText) || ''",
        )
        if isinstance(body_text, str) and text in body_text:
            return
        await asyncio.sleep(_POLL_INTERVAL_S)
    raise ActionTimeoutError(
        _WAIT_ACTION_NAME,
        timeout_ms,
        reason=f"Timed out waiting for text {text!r}.",
    )


async def _wait_for_url(
    ctx: PageInteractContext,
    pattern: str,
    timeout_ms: int,
    deadline: float,
) -> None:
    while time.monotonic() < deadline:
        current = ctx.page.url
        if pattern in current or fnmatch.fnmatch(current, pattern):
            return
        await asyncio.sleep(_POLL_INTERVAL_S)
    raise ActionTimeoutError(
        _WAIT_ACTION_NAME,
        timeout_ms,
        reason=f"Timed out waiting for URL matching {pattern!r}.",
    )


async def interact_page_wait(
    ctx: PageInteractContext,
    options: WaitOptions,
) -> dict[str, object]:
    """Wait for duration, load state, selector state, text content, or URL match."""
    baseline = _capture_baseline(ctx)
    started = time.monotonic()
    deadline = started + (options.timeout_ms / _MS_PER_SECOND)
    matched: list[str] = []

    if options.duration_ms is not None:
        await asyncio.sleep(options.duration_ms / _MS_PER_SECOND)
        matched.append(f"duration_ms={options.duration_ms}")
    if options.load_state is not None:
        await _wait_for_load_state(ctx, options, deadline)
        matched.append(f"load_state={options.load_state.value}")
    if options.selector is not None:
        await _wait_for_selector(ctx, options, deadline)
        matched.append(f"selector={options.selector}({options.state.value})")
    if options.text is not None:
        await _wait_for_text(ctx, options.text, options.timeout_ms, deadline)
        matched.append(f"text={options.text!r}")
    if options.url is not None:
        await _wait_for_url(ctx, options.url, options.timeout_ms, deadline)
        matched.append(f"url={options.url!r}")

    waited_ms = round((time.monotonic() - started) * _MS_PER_SECOND, 1)
    return await _finalize_action(
        ctx,
        _WAIT_ACTION_NAME,
        baseline,
        extra={"waited_ms": waited_ms, "matched": matched},
    )


async def _box_for_cdp_target(
    ctx: PageInteractContext,
    target_label: str,
    params: dict[str, object],
) -> _ElementBox:
    try:
        await ctx.send_cdp("DOM.scrollIntoViewIfNeeded", params)
    except _CDP_ERRORS as exc:
        raise ElementNotFoundError(
            target_label,
            reason=f"Target '{target_label}' is stale or detached.",
            details={**params, "stale": True},
        ) from exc

    box: _ElementBox | None = None
    try:
        quad_resp = await ctx.send_cdp("DOM.getContentQuads", params)
        quads = quad_resp.get("quads")
        if isinstance(quads, list) and quads:
            box = _box_from_flat_coords(quads[0])
    except _CDP_ERRORS:
        box = None

    if box is None:
        try:
            model_resp = await ctx.send_cdp("DOM.getBoxModel", params)
            model = model_resp.get("model")
            if isinstance(model, dict):
                box = _box_from_flat_coords(model.get("content") or model.get("border"))
        except _CDP_ERRORS as exc:
            raise ElementNotFoundError(
                target_label,
                reason=f"Target '{target_label}' could not be located in layout.",
                details={**params, "stale": True},
            ) from exc

    if box is None or box.width <= 0 or box.height <= 0:
        raise ElementNotActionableError(
            target_label,
            reason=f"Target '{target_label}' has zero visible area.",
            details=params,
        )
    return box


async def _cdp_query_node_id(ctx: PageInteractContext, selector: str) -> int:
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
            return node_id
    raise ElementNotFoundError(selector)


async def _capture_cdp_screenshot(
    ctx: PageInteractContext,
    options: ScreenshotOptions,
    *,
    clip: _ElementBox | None = None,
) -> bytes:
    params: dict[str, object] = {"format": options.image_format.value}
    if options.quality is not None:
        params["quality"] = options.quality
    if options.full_page:
        params["captureBeyondViewport"] = True
    if clip is not None:
        params["clip"] = {
            "x": clip.x,
            "y": clip.y,
            "width": clip.width,
            "height": clip.height,
            "scale": 1,
        }
    resp = await ctx.send_cdp("Page.captureScreenshot", params)
    raw_data = resp.get("data")
    if not isinstance(raw_data, str) or not raw_data:
        msg = "Page.captureScreenshot returned empty image data."
        raise ElementNotActionableError(_PAGE_TARGET_LABEL, reason=msg)
    try:
        return base64.b64decode(raw_data, validate=False)
    except (ValueError, binascii.Error) as exc:
        msg = f"Failed to decode screenshot image payload: {exc}"
        raise ElementNotActionableError(_PAGE_TARGET_LABEL, reason=msg) from exc


async def _capture_selector_screenshot(
    ctx: PageInteractContext,
    selector: str,
    options: ScreenshotOptions,
) -> tuple[bytes, dict[str, object]]:
    locator_fn = getattr(ctx.page, "locator", None)
    if callable(locator_fn):
        loc = locator_fn(selector)
        loc_shot = getattr(loc, "screenshot", None)
        if callable(loc_shot):
            shot_kwargs: dict[str, object] = {
                "type": options.image_format.value,
                "timeout": options.timeout_ms,
            }
            if options.quality is not None:
                shot_kwargs["quality"] = options.quality
            try:
                raw = await loc_shot(**shot_kwargs)
            except _page_action_error_types() as exc:
                raise _translate_exception(
                    selector,
                    exc,
                    action="screenshot",
                    timeout_ms=options.timeout_ms,
                ) from exc
            if isinstance(raw, (bytes, bytearray)):
                return bytes(raw), {"selector": selector}
    node_id = await _cdp_query_node_id(ctx, selector)
    box = await _box_for_cdp_target(ctx, selector, {"nodeId": node_id})
    raw = await _capture_cdp_screenshot(ctx, options, clip=box)
    return raw, {"selector": selector, "node_id": node_id}


async def _capture_screenshot_bytes(
    ctx: PageInteractContext,
    options: ScreenshotOptions,
) -> tuple[bytes, dict[str, object] | None]:
    target = options.target
    if target is not None and target.ref is not None:
        entry, box = await _resolve_ref_box(ctx, target.ref)
        raw = await _capture_cdp_screenshot(ctx, options, clip=box)
        meta: dict[str, object] = {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
            "x": box.x,
            "y": box.y,
            "width": box.width,
            "height": box.height,
        }
        return raw, meta

    if target is not None and target.selector is not None:
        return await _capture_selector_screenshot(ctx, target.selector, options)

    shot_fn = getattr(ctx.page, "screenshot", None)
    if callable(shot_fn):
        shot_kwargs: dict[str, object] = {
            "type": options.image_format.value,
            "full_page": options.full_page,
            "timeout": options.timeout_ms,
        }
        if options.quality is not None:
            shot_kwargs["quality"] = options.quality
        try:
            raw = await shot_fn(**shot_kwargs)
        except _page_action_error_types() as exc:
            raise _translate_exception(
                _PAGE_TARGET_LABEL,
                exc,
                action="screenshot",
                timeout_ms=options.timeout_ms,
            ) from exc
        if isinstance(raw, (bytes, bytearray)):
            return bytes(raw), None

    return await _capture_cdp_screenshot(ctx, options), None


def _write_screenshot_bytes(raw_path: str, raw_bytes: bytes) -> str:
    out_path = Path(raw_path).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw_bytes)
    return str(out_path.resolve())


async def interact_page_screenshot(
    ctx: PageInteractContext,
    options: ScreenshotOptions | None = None,
) -> dict[str, object]:
    """Capture a viewport, full-page, or element screenshot."""
    opts = options if options is not None else ScreenshotOptions()
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    raw_bytes, target_meta = await _capture_screenshot_bytes(ctx, opts)
    saved_path = (
        await asyncio.to_thread(_write_screenshot_bytes, opts.path, raw_bytes)
        if opts.path is not None
        else None
    )

    include_b64 = opts.include_base64 if opts.include_base64 is not None else (opts.path is None)
    extra: dict[str, object] = {
        "format": opts.image_format.value,
        "mime_type": f"image/{opts.image_format.value}",
        "bytes": len(raw_bytes),
        "full_page": opts.full_page,
        "path": saved_path,
    }
    if target_meta is not None:
        extra["target"] = target_meta
    if include_b64:
        extra["base64"] = base64.b64encode(raw_bytes).decode("ascii")
    return await _finalize_action(ctx, "screenshot", baseline, extra=extra)


def _resolve_upload_files(raw_files: tuple[str, ...]) -> list[str]:
    resolved: list[str] = []
    for raw in raw_files:
        candidate = Path(raw).expanduser()
        if not candidate.exists() or not candidate.is_file():
            msg = f"Upload file does not exist: {raw}"
            raise InvalidRequestError(msg, details={"file": raw})
        resolved.append(str(candidate.resolve()))
    return resolved


async def interact_page_upload(
    ctx: PageInteractContext,
    options: UploadOptions,
) -> dict[str, object]:
    """Attach one or more local files to a file input element."""
    resolved_files = await asyncio.to_thread(_resolve_upload_files, options.files)
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target = options.target
    if target.ref is not None:
        entry = ctx.ref_registry.resolve(ctx.tab_id, target.ref)
        try:
            await ctx.send_cdp(
                "DOM.setFileInputFiles",
                {"backendNodeId": entry.backend_node_id, "files": resolved_files},
            )
        except _CDP_ERRORS as exc:
            detail = str(exc)
            if "Could not find node" in detail or "detached" in detail.lower():
                raise ElementNotFoundError(
                    target.ref,
                    reason=f"Element ref '{target.ref}' is stale or detached.",
                    details={"backend_node_id": entry.backend_node_id, "stale": True},
                ) from exc
            raise ElementNotActionableError(
                target.ref,
                reason=detail or f"Element ref '{target.ref}' cannot accept uploaded files.",
            ) from exc
        target_meta: dict[str, object] = {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
        }
    else:
        selector = str(target.selector)
        set_files_fn = getattr(ctx.page, "set_input_files", None)
        if callable(set_files_fn):
            await _run_selector_with_retry(
                "upload",
                selector,
                options.timeout_ms,
                lambda _force: set_files_fn(selector, resolved_files, timeout=options.timeout_ms),
                force=False,
            )
            target_meta = {"selector": selector}
        else:
            node_id = await _cdp_query_node_id(ctx, selector)
            await ctx.send_cdp(
                "DOM.setFileInputFiles",
                {"nodeId": node_id, "files": resolved_files},
            )
            target_meta = {"selector": selector, "node_id": node_id}

    return await _finalize_action(
        ctx,
        "upload",
        baseline,
        extra={
            "target": target_meta,
            "files": resolved_files,
            "file_count": len(resolved_files),
        },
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


def _clean_js_expression(expression: str) -> str:
    return expression.strip().removesuffix(";").strip()


def _build_page_cdp_expression(options: EvalOptions) -> str:
    cleaned = _clean_js_expression(options.expression)
    if options.has_arg:
        encoded_arg = json.dumps(options.arg, allow_nan=False)
        return (
            f"((__fn, __arg) => typeof __fn === 'function' ? __fn(__arg) : __fn)"
            f"(({cleaned}), {encoded_arg})"
        )
    return f"((__fn) => typeof __fn === 'function' ? __fn() : __fn)(({cleaned}))"


def _build_element_cdp_function(expression: str) -> str:
    cleaned = _clean_js_expression(expression)
    return (
        "function(arg) {\n"
        "  const __target = this;\n"
        f"  const __fn = ({cleaned});\n"
        '  return typeof __fn === "function"\n'
        "    ? (arguments.length > 0 ? __fn.call(__target, __target, arg) "
        ": __fn.call(__target, __target))\n"
        "    : __fn;\n"
        "}"
    )


def _extract_cdp_eval_value(resp: dict[str, object]) -> tuple[object, bool]:
    exc_details = resp.get("exceptionDetails")
    if isinstance(exc_details, dict):
        exc_obj = exc_details.get("exception")
        description = exc_obj.get("description") if isinstance(exc_obj, dict) else None
        text = exc_details.get("text")
        msg = str(description or text or "JavaScript evaluation failed.")
        raise EvalError(msg, details={"exception": exc_details})

    result = resp.get("result")
    if not isinstance(result, dict):
        return (None, True)
    remote_type = result.get("type")
    if remote_type == "undefined":
        return (None, True)
    if "value" not in result:
        msg = (
            "Evaluation result is not JSON-serializable; "
            "return a primitive, array, or plain object."
        )
        raise EvalError(msg, details={"remote_type": remote_type})
    return (result["value"], False)


def _classify_eval_result(value: object, *, is_undefined: bool) -> str:
    if is_undefined:
        return "undefined"
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError) as exc:
        msg = f"Evaluation result is not JSON-serializable: {exc}"
        raise EvalError(msg) from exc

    type_map: dict[type[object], str] = {
        bool: "boolean",
        int: "number",
        float: "number",
        str: "string",
        list: "array",
        dict: "object",
    }
    if value is None:
        return "null"
    return type_map.get(type(value), "object")


async def _eval_on_cdp_node(
    ctx: PageInteractContext,
    target_label: str,
    resolve_params: dict[str, object],
    options: EvalOptions,
) -> tuple[object, bool]:
    try:
        resolved = await ctx.send_cdp("DOM.resolveNode", resolve_params)
    except _CDP_ERRORS as exc:
        raise ElementNotFoundError(
            target_label,
            reason=f"Target '{target_label}' is stale or detached.",
            details={**resolve_params, "stale": True},
        ) from exc

    obj = resolved.get("object")
    object_id = obj.get("objectId") if isinstance(obj, dict) else None
    if not isinstance(object_id, str) or not object_id:
        raise ElementNotFoundError(
            target_label,
            reason=f"Target '{target_label}' could not be resolved to a DOM object.",
            details={**resolve_params, "stale": True},
        )

    cdp_args = [{"value": options.arg}] if options.has_arg else []
    try:
        resp = await asyncio.wait_for(
            ctx.send_cdp(
                "Runtime.callFunctionOn",
                {
                    "objectId": object_id,
                    "functionDeclaration": _build_element_cdp_function(options.expression),
                    "arguments": cdp_args,
                    "returnByValue": True,
                    "awaitPromise": options.await_promise,
                },
            ),
            timeout=options.timeout_ms / _MS_PER_SECOND,
        )
    except TimeoutError as exc:
        raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
    return _extract_cdp_eval_value(resp)


async def _eval_on_selector(
    ctx: PageInteractContext,
    selector: str,
    options: EvalOptions,
) -> tuple[object, bool]:
    locator_fn = getattr(ctx.page, "locator", None)
    if options.await_promise and callable(locator_fn):
        loc = locator_fn(selector)
        loc_eval = getattr(loc, "evaluate", None)
        if callable(loc_eval):
            coro = (
                loc_eval(options.expression, options.arg, timeout=options.timeout_ms)
                if options.has_arg
                else loc_eval(options.expression, timeout=options.timeout_ms)
            )
            try:
                value = await asyncio.wait_for(
                    coro,
                    timeout=options.timeout_ms / _MS_PER_SECOND,
                )
            except TimeoutError as exc:
                raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
            except _page_action_error_types() as exc:
                if "Selector not found" in str(exc):
                    raise ElementNotFoundError(selector, reason=str(exc)) from exc
                msg = str(exc)
                raise EvalError(msg, details={"target": selector}) from exc
            return (value, False)

    node_id = await _cdp_query_node_id(ctx, selector)
    return await _eval_on_cdp_node(ctx, selector, {"nodeId": node_id}, options)


async def _eval_on_page(ctx: PageInteractContext, options: EvalOptions) -> tuple[object, bool]:
    eval_fn = getattr(ctx.page, "evaluate", None)
    if options.await_promise and callable(eval_fn):
        coro = (
            eval_fn(options.expression, options.arg)
            if options.has_arg
            else eval_fn(options.expression)
        )
        try:
            value = await asyncio.wait_for(coro, timeout=options.timeout_ms / _MS_PER_SECOND)
        except TimeoutError as exc:
            raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
        except _page_action_error_types() as exc:
            msg = str(exc)
            raise EvalError(msg) from exc
        return (value, False)

    try:
        resp = await asyncio.wait_for(
            ctx.send_cdp(
                "Runtime.evaluate",
                {
                    "expression": _build_page_cdp_expression(options),
                    "returnByValue": True,
                    "awaitPromise": options.await_promise,
                },
            ),
            timeout=options.timeout_ms / _MS_PER_SECOND,
        )
    except TimeoutError as exc:
        raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
    return _extract_cdp_eval_value(resp)


async def interact_page_eval(
    ctx: PageInteractContext,
    options: EvalOptions,
) -> dict[str, object]:
    """Evaluate a JavaScript expression or function on the active page or element."""
    baseline = _capture_baseline(ctx)
    target = options.target
    target_meta: dict[str, object] | None = None

    if target is not None and target.ref is not None:
        entry = ctx.ref_registry.resolve(ctx.tab_id, target.ref)
        value, is_undefined = await _eval_on_cdp_node(
            ctx,
            target.ref,
            {"backendNodeId": entry.backend_node_id},
            options,
        )
        target_meta = {"ref": entry.ref, "backend_node_id": entry.backend_node_id}
    elif target is not None and target.selector is not None:
        value, is_undefined = await _eval_on_selector(ctx, target.selector, options)
        target_meta = {"selector": target.selector}
    else:
        value, is_undefined = await _eval_on_page(ctx, options)

    result_type = _classify_eval_result(value, is_undefined=is_undefined)
    extra: dict[str, object] = {"result": value, "result_type": result_type}
    if target_meta is not None:
        extra["target"] = target_meta
    return await _finalize_action(ctx, _EVAL_ACTION_NAME, baseline, extra=extra)
