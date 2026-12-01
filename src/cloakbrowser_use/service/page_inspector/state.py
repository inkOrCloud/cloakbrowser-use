# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page state collector (page.state)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.page import (
    ActiveElementInfo,
    FrameInfo,
    PageState,
    ScrollState,
    ViewportState,
)

if TYPE_CHECKING:
    from cloakbrowser_use.service.page_inspector.common import (
        PageInspectContext,
    )
from cloakbrowser_use.service.page_inspector.common import (
    _as_dict,
    _as_float,
    _as_str,
    _safe_send_cdp,
)
from cloakbrowser_use.service.page_inspector.constants import (
    CDP_SAFE_ERRORS,
    MAX_ACTIVE_TEXT_LEN,
    SCROLL_EPSILON,
)

_PAGE_STATE_JS = f"""(() => {{
  const doc = document;
  const root = doc.documentElement;
  const body = doc.body;
  const el = doc.activeElement;
  let active = null;
  if (el && el !== body && el !== root && el.tagName) {{
    const tag = el.tagName.toLowerCase();
    const role = el.getAttribute("role");
    const type = el.getAttribute("type");
    const rawText = (el.innerText || el.value || "").trim();
    active = {{
      tag,
      id: el.id || null,
      name: el.getAttribute("name") || null,
      role: role || null,
      type: type || null,
      is_editable: Boolean(
        el.isContentEditable || tag === "input" || tag === "textarea" || tag === "select"
      ),
      text: rawText ? rawText.slice(0, {MAX_ACTIVE_TEXT_LEN}) : null,
    }};
  }}
  return {{
    ready_state: doc.readyState || "unknown",
    visibility_state: doc.visibilityState || "unknown",
    has_focus: typeof doc.hasFocus === "function" ? doc.hasFocus() : false,
    lang: (root && root.lang) || "",
    charset: doc.characterSet || "",
    device_pixel_ratio: window.devicePixelRatio || 1.0,
    inner_width: window.innerWidth || 0,
    inner_height: window.innerHeight || 0,
    scroll_x: window.scrollX || 0,
    scroll_y: window.scrollY || 0,
    scroll_width: (root && root.scrollWidth) || (body && body.scrollWidth) || 0,
    scroll_height: (root && root.scrollHeight) || (body && body.scrollHeight) || 0,
    active_element: active,
  }};
}})()"""


async def _evaluate_page_state(ctx: PageInspectContext) -> dict[str, object]:
    evaluate = getattr(ctx.page, "evaluate", None)
    if callable(evaluate):
        try:
            raw = await evaluate(_PAGE_STATE_JS)
        except CDP_SAFE_ERRORS:
            return {}
        return _as_dict(raw)

    resp = await _safe_send_cdp(
        ctx.send_cdp,
        "Runtime.evaluate",
        {"expression": _PAGE_STATE_JS, "returnByValue": True},
    )
    result_obj = _as_dict(resp.get("result"))
    return _as_dict(result_obj.get("value"))


def _flatten_frame_tree(
    node: dict[str, object],
    parent_frame_id: str | None,
    out: list[FrameInfo],
) -> None:
    frame = _as_dict(node.get("frame"))
    frame_id = _as_str(frame.get("id"))
    if frame_id:
        out.append(
            FrameInfo(
                frame_id=frame_id,
                url=_as_str(frame.get("url")) or "",
                name=_as_str(frame.get("name")) or "",
                parent_frame_id=parent_frame_id,
                is_main=parent_frame_id is None,
            )
        )
    children = node.get("childFrames")
    if isinstance(children, list):
        for child in children:
            child_dict = _as_dict(child)
            if child_dict:
                _flatten_frame_tree(child_dict, frame_id or parent_frame_id, out)


def _parse_active_element(raw_active: object) -> ActiveElementInfo | None:
    active = _as_dict(raw_active)
    tag = _as_str(active.get("tag"))
    if not tag:
        return None
    return ActiveElementInfo(
        tag=tag,
        element_id=_as_str(active.get("id")),
        name=_as_str(active.get("name")),
        role=_as_str(active.get("role")),
        input_type=_as_str(active.get("type")),
        is_editable=bool(active.get("is_editable", False)),
        text=_as_str(active.get("text")),
    )


def _pick_metric_dict(metrics: dict[str, object], primary: str, fallback: str) -> dict[str, object]:
    first = _as_dict(metrics.get(primary))
    if first:
        return first
    return _as_dict(metrics.get(fallback))


def _build_viewport_and_scroll(
    metrics: dict[str, object],
    js_state: dict[str, object],
) -> tuple[ViewportState, ScrollState]:
    visual = _pick_metric_dict(metrics, "cssVisualViewport", "visualViewport")
    layout = _pick_metric_dict(metrics, "cssLayoutViewport", "layoutViewport")
    content = _pick_metric_dict(metrics, "cssContentSize", "contentSize")

    width = int(
        _as_float(
            visual.get("clientWidth") or layout.get("clientWidth") or js_state.get("inner_width"),
            0.0,
        )
    )
    height = int(
        _as_float(
            visual.get("clientHeight")
            or layout.get("clientHeight")
            or js_state.get("inner_height"),
            0.0,
        )
    )
    dpr = _as_float(js_state.get("device_pixel_ratio"), 1.0) or 1.0
    scale = _as_float(visual.get("scale"), 1.0) or 1.0

    scroll_x = _as_float(visual.get("pageX") or layout.get("pageX") or js_state.get("scroll_x"))
    scroll_y = _as_float(visual.get("pageY") or layout.get("pageY") or js_state.get("scroll_y"))
    scroll_w = _as_float(content.get("width") or js_state.get("scroll_width"), float(width))
    scroll_h = _as_float(content.get("height") or js_state.get("scroll_height"), float(height))

    max_x = max(0.0, scroll_w - float(width))
    max_y = max(0.0, scroll_h - float(height))
    at_top = scroll_y <= SCROLL_EPSILON
    at_bottom = scroll_y >= max_y - SCROLL_EPSILON

    return (
        ViewportState(width=width, height=height, device_pixel_ratio=dpr, scale=scale),
        ScrollState(
            x=scroll_x,
            y=scroll_y,
            scroll_width=scroll_w,
            scroll_height=scroll_h,
            max_x=max_x,
            max_y=max_y,
            at_top=at_top,
            at_bottom=at_bottom,
        ),
    )


async def collect_page_state(ctx: PageInspectContext) -> dict[str, object]:
    """Collect active page metadata, layout/scroll metrics, frames, and active element."""
    url = ctx.page.url
    title = await ctx.page.title()
    metrics = await _safe_send_cdp(ctx.send_cdp, "Page.getLayoutMetrics", None)
    frame_resp = await _safe_send_cdp(ctx.send_cdp, "Page.getFrameTree", None)
    js_state = await _evaluate_page_state(ctx)

    frames: list[FrameInfo] = []
    frame_tree = _as_dict(frame_resp.get("frameTree"))
    if frame_tree:
        _flatten_frame_tree(frame_tree, None, frames)

    viewport, scroll = _build_viewport_and_scroll(metrics, js_state)
    state = PageState(
        tab_id=ctx.tab_id,
        url=url,
        title=title,
        ready_state=_as_str(js_state.get("ready_state")) or "unknown",
        visibility_state=_as_str(js_state.get("visibility_state")) or "unknown",
        has_focus=bool(js_state.get("has_focus", False)),
        lang=_as_str(js_state.get("lang")) or "",
        charset=_as_str(js_state.get("charset")) or "",
        viewport=viewport,
        scroll=scroll,
        frames=tuple(frames),
        active_element=_parse_active_element(js_state.get("active_element")),
        browser_id=ctx.browser_id,
        connection_id=ctx.connection_id,
    )
    return state.to_dict()
