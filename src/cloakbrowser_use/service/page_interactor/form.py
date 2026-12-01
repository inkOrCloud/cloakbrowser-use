# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Select and check executors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotActionableError,
)
from cloakbrowser_use.service.page_interactor.cdp import (
    _call_on_backend_node,
    _require_mouse,
    _resolve_ref_box,
)
from cloakbrowser_use.service.page_interactor.constants import _PAGE_ERRORS
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)
from cloakbrowser_use.service.page_interactor.errors import _run_selector_with_retry
from cloakbrowser_use.service.page_interactor.occlusion import _resolve_actionable_ref_box
from cloakbrowser_use.service.page_interactor.scripts import _CHECK_STATE_JS, _SELECT_OPTION_JS

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        CheckOptions,
        SelectOptions,
    )
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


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
    entry, box = await _resolve_actionable_ref_box(
        ctx,
        ref,
        force=options.force,
        timeout_ms=options.timeout_ms,
    )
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
