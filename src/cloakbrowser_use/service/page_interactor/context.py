# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Execution context, baselines, and result finalization for page interaction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.service.page_inspector import PageInspectContext
from cloakbrowser_use.service.page_interactor.constants import _PAGE_ERRORS

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from cloakbrowser_use.service.dialog_manager import DialogManager
    from cloakbrowser_use.service.driver import PageProtocol
    from cloakbrowser_use.service.element_refs import ElementRefRegistry
    from cloakbrowser_use.service.page_inspector import CDPSender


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
