# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Pre-click occlusion (hit-target) detection for element refs."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import ElementNotActionableError
from cloakbrowser_use.service.page_interactor.cdp import (
    _call_on_backend_node,
    _resolve_ref_box,
)
from cloakbrowser_use.service.page_interactor.constants import (
    _MS_PER_SECOND,
    _OCCLUSION_RETRY_INTERVAL_S,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.page import ElementRefEntry
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
        _ElementBox,
    )

# Marker `__hit_test` is used by test fakes to recognise this function.
_HIT_TEST_JS = """function(x, y) {
  // __hit_test
  if (window.parent !== window) { return { status: "skipped" }; }
  let hit = document.elementFromPoint(x, y);
  while (hit && hit.shadowRoot) {
    const inner = hit.shadowRoot.elementFromPoint(x, y);
    if (!inner || inner === hit) { break; }
    hit = inner;
  }
  if (!hit) { return { status: "skipped" }; }
  let node = hit;
  while (node) {
    if (node === this) { return { status: "ok" }; }
    if (node.tagName === "LABEL" && node.control === this) { return { status: "ok" }; }
    node = node.parentNode || node.host;
  }
  let by = (hit.tagName || "").toLowerCase();
  if (hit.id) { by += "#" + hit.id; }
  if (typeof hit.className === "string" && hit.className.trim()) {
    by += "." + hit.className.trim().split(/\\s+/).slice(0, 3).join(".");
  }
  return { status: "covered", by: by };
}"""


async def _find_blocker(
    ctx: PageInteractContext,
    ref: str,
    entry: ElementRefEntry,
    box: _ElementBox,
) -> str | None:
    """Return a description of the element covering the box center, or None if clear."""
    try:
        result = await _call_on_backend_node(
            ctx,
            ref,
            entry.backend_node_id,
            _HIT_TEST_JS,
            [box.cx, box.cy],
        )
    except ElementNotActionableError:
        return None
    if isinstance(result, dict) and result.get("status") == "covered":
        by = result.get("by")
        return str(by) if by else "unknown element"
    return None


async def _resolve_actionable_ref_box(
    ctx: PageInteractContext,
    ref: str,
    *,
    force: bool,
    timeout_ms: int,
) -> tuple[ElementRefEntry, _ElementBox]:
    """Resolve a ref box and wait until its center point is not covered by another element.

    Raises ``ElementNotActionableError`` (with ``details["covered_by"]``) when the element
    is still covered after ``timeout_ms``. ``force=True`` skips the check entirely.
    """
    entry, box = await _resolve_ref_box(ctx, ref)
    if force:
        return entry, box

    deadline = asyncio.get_running_loop().time() + timeout_ms / _MS_PER_SECOND
    while True:
        blocker = await _find_blocker(ctx, ref, entry, box)
        if blocker is None:
            return entry, box
        if asyncio.get_running_loop().time() >= deadline:
            raise ElementNotActionableError(
                ref,
                reason=(
                    f"Element ref '{ref}' is covered by <{blocker}> at "
                    f"({box.cx:.0f}, {box.cy:.0f}); pass force=true to click anyway."
                ),
                details={
                    "tab_id": ctx.tab_id,
                    "backend_node_id": entry.backend_node_id,
                    "covered_by": blocker,
                    "x": box.cx,
                    "y": box.cy,
                },
            )
        await asyncio.sleep(_OCCLUSION_RETRY_INTERVAL_S)
        entry, box = await _resolve_ref_box(ctx, ref)
