# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Wait executor and condition pollers."""

from __future__ import annotations

import asyncio
import fnmatch
import time
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ActionTimeoutError,
)
from cloakbrowser_use.protocol.interaction import (
    LoadState,
    WaitState,
)
from cloakbrowser_use.service.page_interactor.constants import (
    _MS_PER_SECOND,
    _POLL_INTERVAL_S,
    _WAIT_ACTION_NAME,
    _page_action_error_types,
)
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _eval_expression,
    _finalize_action,
)
from cloakbrowser_use.service.page_interactor.errors import _translate_exception

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        WaitOptions,
    )
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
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
