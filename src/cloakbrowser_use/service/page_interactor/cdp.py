# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CDP element-box resolution and node-call helpers for page interaction."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotActionableError,
    ElementNotFoundError,
)
from cloakbrowser_use.service.page_interactor.constants import (
    _CDP_ERRORS,
    _MIN_QUAD_COORDS,
    _PAGE_TARGET_LABEL,
)
from cloakbrowser_use.service.page_interactor.context import _ElementBox

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.page import ElementRefEntry
    from cloakbrowser_use.service.driver import PageProtocol
    from cloakbrowser_use.service.page_interactor.context import PageInteractContext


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
