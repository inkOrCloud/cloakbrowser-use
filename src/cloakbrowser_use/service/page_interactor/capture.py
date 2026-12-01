# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Screenshot executor."""

from __future__ import annotations

import asyncio
import base64
import binascii
from pathlib import Path
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotActionableError,
)
from cloakbrowser_use.protocol.interaction import (
    ScreenshotOptions,
)
from cloakbrowser_use.service.page_interactor.cdp import (
    _box_for_cdp_target,
    _cdp_query_node_id,
    _resolve_ref_box,
)
from cloakbrowser_use.service.page_interactor.constants import (
    _PAGE_TARGET_LABEL,
    _page_action_error_types,
)
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)
from cloakbrowser_use.service.page_interactor.errors import _translate_exception

if TYPE_CHECKING:
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
        _ElementBox,
    )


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
