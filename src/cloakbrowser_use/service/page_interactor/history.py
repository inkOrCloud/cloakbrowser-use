# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Back, forward, and reload executors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)

if TYPE_CHECKING:
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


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
