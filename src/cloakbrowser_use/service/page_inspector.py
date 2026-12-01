# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page inspection collectors for page.state, page.dom, and page.axtree."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import ElementNotFoundError
from cloakbrowser_use.protocol.page import (
    ActiveElementInfo,
    AxTreeOptions,
    DomFormat,
    DomSnapshotOptions,
    FrameInfo,
    PageState,
    ScrollState,
    ViewportState,
)
from cloakbrowser_use.service.element_refs import ElementRefSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.driver import PageProtocol
    from cloakbrowser_use.service.element_refs import ElementRefRegistry

CDPSender = Callable[[str, dict[str, object] | None], Awaitable[dict[str, object]]]

MAX_ATTR_VALUE_LEN = 200
MAX_ACTIVE_TEXT_LEN = 120
SCROLL_EPSILON = 1.0

DOM_NODE_TYPE_ELEMENT = 1
DOM_NODE_TYPE_TEXT = 3
DOM_NODE_TYPE_DOCUMENT = 9
PAIR_STRIDE = 2

SKIP_DOM_TAGS = frozenset({"script", "style", "noscript", "template"})
NON_REF_DOM_TAGS = frozenset(
    {
        "html",
        "head",
        "body",
        "meta",
        "link",
        "script",
        "style",
        "noscript",
        "template",
        "title",
        "br",
        "hr",
    }
)
BLOCK_DOM_TAGS = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "form",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "td",
        "th",
        "tr",
        "ul",
    }
)

INTERACTIVE_AX_ROLES = frozenset(
    {
        "button",
        "checkbox",
        "combobox",
        "gridcell",
        "link",
        "listbox",
        "menu",
        "menubar",
        "menuitem",
        "menuitemcheckbox",
        "menuitemradio",
        "option",
        "radio",
        "scrollbar",
        "searchbox",
        "slider",
        "spinbutton",
        "switch",
        "tab",
        "textbox",
        "treeitem",
    }
)
NON_REF_AX_ROLES = frozenset(
    {
        "RootWebArea",
        "WebArea",
        "StaticText",
        "InlineTextBox",
        "LineBreak",
        "Iframe",
    }
)
COLLAPSIBLE_AX_ROLES = frozenset({"generic", "none", "presentation", "InlineTextBox"})
KEEP_AX_PROPERTIES = frozenset(
    {
        "autocomplete",
        "checked",
        "disabled",
        "editable",
        "expanded",
        "focusable",
        "focused",
        "haspopup",
        "keyshortcuts",
        "level",
        "modal",
        "multiselectable",
        "pressed",
        "readonly",
        "required",
        "selected",
        "url",
        "valuemax",
        "valuemin",
        "valuetext",
    }
)
CDP_SAFE_ERRORS = (OSError, RuntimeError, TimeoutError, TypeError, ValueError, KeyError)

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


@dataclass(frozen=True)
class PageInspectContext:
    """Execution context passed to page state, DOM, and AXTree collectors."""

    tab_id: str
    page: PageProtocol
    send_cdp: CDPSender
    ref_registry: ElementRefRegistry
    browser_id: str
    connection_id: str


@dataclass
class _DomWalkState:
    ctx: PageInspectContext
    options: DomSnapshotOptions
    snapshot_id: str | None
    node_count: int = 0
    ref_count: int = 0
    truncated: bool = False


@dataclass(frozen=True)
class _ParsedAxNode:
    node_id: str
    role: str
    name: str | None
    value: object | None
    description: str | None
    ignored: bool
    backend_node_id: int | None
    properties: dict[str, object]
    child_ids: tuple[str, ...]
    parent_id: str | None


@dataclass
class _AxBuildState:
    ctx: PageInspectContext
    options: AxTreeOptions
    node_map: dict[str, _ParsedAxNode]
    snapshot_id: str | None
    visited: set[str] = field(default_factory=set)
    node_count: int = 0
    ref_count: int = 0
    truncated: bool = False


def _as_dict(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        return value
    return {}


def _as_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _as_float(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def _as_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _truncate_text(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return f"{value[:limit]}..."


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


async def _safe_send_cdp(
    send_cdp: CDPSender,
    method: str,
    params: dict[str, object] | None = None,
) -> dict[str, object]:
    try:
        return await send_cdp(method, params)
    except CDP_SAFE_ERRORS:
        return {}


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


def _iter_dom_subnodes(node: dict[str, object]) -> list[dict[str, object]]:
    subnodes: list[dict[str, object]] = []
    for key in ("children", "shadowRoots"):
        items = node.get(key)
        if isinstance(items, list):
            subnodes.extend(_as_dict(item) for item in items if isinstance(item, dict))
    content_doc = node.get("contentDocument")
    if isinstance(content_doc, dict):
        subnodes.append(content_doc)
    return subnodes


def _find_node_by_id(node: dict[str, object], target_node_id: int) -> dict[str, object] | None:
    if _as_int(node.get("nodeId")) == target_node_id:
        return node
    for child in _iter_dom_subnodes(node):
        found = _find_node_by_id(child, target_node_id)
        if found is not None:
            return found
    return None


def _unwrap_document_root(node: dict[str, object]) -> dict[str, object]:
    if _as_int(node.get("nodeType")) != DOM_NODE_TYPE_DOCUMENT:
        return node
    children = node.get("children")
    if not isinstance(children, list):
        return node
    element_children = [
        item
        for item in children
        if isinstance(item, dict) and _as_int(item.get("nodeType")) == DOM_NODE_TYPE_ELEMENT
    ]
    for child in element_children:
        tag = (_as_str(child.get("localName")) or _as_str(child.get("nodeName")) or "").lower()
        if tag == "html":
            return child
    return element_children[0] if element_children else node


def _parse_dom_attributes(raw_attrs: object) -> dict[str, str]:
    if not isinstance(raw_attrs, list):
        return {}
    attrs: dict[str, str] = {}
    for index in range(0, len(raw_attrs) - 1, PAIR_STRIDE):
        key = raw_attrs[index]
        val = raw_attrs[index + 1]
        if isinstance(key, str) and isinstance(val, str):
            attrs[key] = _truncate_text(val, MAX_ATTR_VALUE_LEN)
    return attrs


def _dict_items(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _collect_text_children(
    node: dict[str, object],
    *,
    pierce_shadow: bool,
    pieces: list[str],
) -> None:
    for child in _dict_items(node.get("children")):
        _collect_text_pieces(child, pierce_shadow=pierce_shadow, pieces=pieces)
    if not pierce_shadow:
        return
    for shadow in _dict_items(node.get("shadowRoots")):
        _collect_text_pieces(shadow, pierce_shadow=pierce_shadow, pieces=pieces)
    content_doc = node.get("contentDocument")
    if isinstance(content_doc, dict):
        _collect_text_pieces(content_doc, pierce_shadow=pierce_shadow, pieces=pieces)


def _collect_text_pieces(
    node: dict[str, object],
    *,
    pierce_shadow: bool,
    pieces: list[str],
) -> None:
    node_type = _as_int(node.get("nodeType"))
    if node_type == DOM_NODE_TYPE_TEXT:
        cleaned = _normalize_whitespace(_as_str(node.get("nodeValue")) or "")
        if cleaned:
            pieces.append(cleaned)
        return

    tag = (_as_str(node.get("localName")) or _as_str(node.get("nodeName")) or "").lower()
    if node_type == DOM_NODE_TYPE_ELEMENT and tag in SKIP_DOM_TAGS:
        return

    is_block = node_type == DOM_NODE_TYPE_ELEMENT and tag in BLOCK_DOM_TAGS
    if is_block and pieces and pieces[-1] != "\n":
        pieces.append("\n")

    _collect_text_children(node, pierce_shadow=pierce_shadow, pieces=pieces)

    if is_block and pieces and pieces[-1] != "\n":
        pieces.append("\n")


def _join_text_pieces(pieces: list[str]) -> str:
    lines: list[str] = []
    current: list[str] = []
    for piece in pieces:
        if piece == "\n":
            if current:
                lines.append(" ".join(current))
                current = []
        else:
            current.append(piece)
    if current:
        lines.append(" ".join(current))
    return "\n".join(lines)


def _walk_dom_children(
    node: dict[str, object],
    depth: int,
    state: _DomWalkState,
    *,
    shadow_type: str | None = None,
) -> list[dict[str, object] | str]:
    out: list[dict[str, object] | str] = []
    for child in _dict_items(node.get("children")):
        converted = _walk_dom_node(child, depth, state, shadow_type=shadow_type)
        if converted is not None:
            out.append(converted)

    if not state.options.pierce_shadow:
        return out

    for shadow in _dict_items(node.get("shadowRoots")):
        s_type = _as_str(shadow.get("shadowRootType")) or "open"
        out.extend(_walk_dom_children(shadow, depth, state, shadow_type=s_type))
    content_doc = node.get("contentDocument")
    if isinstance(content_doc, dict):
        doc_child = _walk_dom_node(content_doc, depth, state)
        if doc_child is not None:
            out.append(doc_child)
    return out


def _has_dom_descendants(node: dict[str, object], *, pierce_shadow: bool) -> bool:
    children = node.get("children")
    if isinstance(children, list) and children:
        return True
    if not pierce_shadow:
        return False
    shadow_roots = node.get("shadowRoots")
    if isinstance(shadow_roots, list) and shadow_roots:
        return True
    return isinstance(node.get("contentDocument"), dict)


def _finalize_dom_element(
    node: dict[str, object],
    depth: int,
    state: _DomWalkState,
    payload: dict[str, object],
) -> dict[str, object]:
    max_depth = state.options.max_depth
    has_desc = _has_dom_descendants(node, pierce_shadow=state.options.pierce_shadow)
    if max_depth is not None and depth >= max_depth:
        if has_desc:
            state.truncated = True
        return payload

    children = _walk_dom_children(node, depth + 1, state)
    if not children:
        return payload

    text_only = all(isinstance(item, str) for item in children)
    if text_only:
        payload["text"] = " ".join(str(item) for item in children)
    else:
        payload["children"] = [
            item if isinstance(item, dict) else {"text": item} for item in children
        ]
    return payload


def _build_dom_element_payload(
    node: dict[str, object],
    tag: str,
    state: _DomWalkState,
    *,
    shadow_type: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {"tag": tag}
    if shadow_type is not None:
        payload["shadow_root"] = shadow_type

    attrs = _parse_dom_attributes(node.get("attributes"))
    if state.options.include_attributes and attrs:
        payload["attributes"] = attrs

    backend_node_id = _as_int(node.get("backendNodeId"))
    if backend_node_id is not None:
        payload["backend_node_id"] = backend_node_id

    if (
        state.options.assign_refs
        and state.snapshot_id is not None
        and backend_node_id is not None
        and tag not in NON_REF_DOM_TAGS
    ):
        entry = state.ctx.ref_registry.register(
            state.ctx.tab_id,
            state.snapshot_id,
            ElementRefSpec(
                backend_node_id=backend_node_id,
                source="dom",
                tag=tag,
                name=attrs.get("aria-label") or attrs.get("name") or attrs.get("id"),
            ),
        )
        payload["ref"] = entry.ref
        state.ref_count += 1
    return payload


def _walk_dom_node(
    node: dict[str, object],
    depth: int,
    state: _DomWalkState,
    *,
    shadow_type: str | None = None,
) -> dict[str, object] | str | None:
    node_type = _as_int(node.get("nodeType"))
    if node_type == DOM_NODE_TYPE_TEXT:
        cleaned = _normalize_whitespace(_as_str(node.get("nodeValue")) or "")
        return cleaned or None

    if node_type == DOM_NODE_TYPE_DOCUMENT:
        unwrapped = _unwrap_document_root(node)
        return (
            _walk_dom_node(unwrapped, depth, state, shadow_type=shadow_type)
            if unwrapped is not node
            else None
        )

    tag = (_as_str(node.get("localName")) or _as_str(node.get("nodeName")) or "").lower()
    if node_type != DOM_NODE_TYPE_ELEMENT or not tag or tag in SKIP_DOM_TAGS:
        return None

    if state.node_count >= state.options.max_nodes:
        state.truncated = True
        return None
    state.node_count += 1

    payload = _build_dom_element_payload(node, tag, state, shadow_type=shadow_type)
    return _finalize_dom_element(node, depth, state, payload)


async def _resolve_dom_target(
    ctx: PageInspectContext,
    root_node: dict[str, object],
    opts: DomSnapshotOptions,
) -> dict[str, object]:
    if opts.selector is None:
        return root_node

    reason = f"No DOM element matches selector: {opts.selector}"
    sel_details: dict[str, object] = {"selector": opts.selector}
    root_node_id = _as_int(root_node.get("nodeId"))
    if root_node_id is None:
        raise ElementNotFoundError(opts.selector, reason=reason, details=sel_details)

    q_resp = await ctx.send_cdp(
        "DOM.querySelector",
        {"nodeId": root_node_id, "selector": opts.selector},
    )
    target_id = _as_int(q_resp.get("nodeId"))
    if target_id is None or target_id <= 0:
        raise ElementNotFoundError(opts.selector, reason=reason, details=sel_details)

    found = _find_node_by_id(root_node, target_id)
    if found is not None:
        return found

    described = await ctx.send_cdp(
        "DOM.describeNode",
        {"nodeId": target_id, "depth": -1, "pierce": opts.pierce_shadow},
    )
    node_obj = _as_dict(described.get("node"))
    return node_obj or {"nodeId": target_id}


async def _collect_dom_html(
    ctx: PageInspectContext,
    target_node: dict[str, object],
    opts: DomSnapshotOptions,
    meta: dict[str, object],
) -> dict[str, object]:
    params: dict[str, object] = {}
    target_id = _as_int(target_node.get("nodeId"))
    backend_id = _as_int(target_node.get("backendNodeId"))
    if target_id is not None and target_id > 0:
        params["nodeId"] = target_id
    elif backend_id is not None and backend_id > 0:
        params["backendNodeId"] = backend_id

    raw_html = ""
    if params:
        html_resp = await ctx.send_cdp("DOM.getOuterHTML", params)
        raw_html = _as_str(html_resp.get("outerHTML")) or ""

    total_chars = len(raw_html)
    truncated = total_chars > opts.max_chars
    return {
        **meta,
        "format": DomFormat.HTML.value,
        "selector": opts.selector,
        "html": raw_html[: opts.max_chars],
        "total_chars": total_chars,
        "truncated": truncated,
    }


def _collect_dom_text(
    target_node: dict[str, object],
    opts: DomSnapshotOptions,
    meta: dict[str, object],
) -> dict[str, object]:
    pieces: list[str] = []
    _collect_text_pieces(target_node, pierce_shadow=opts.pierce_shadow, pieces=pieces)
    full_text = _join_text_pieces(pieces)
    total_chars = len(full_text)
    truncated = total_chars > opts.max_chars
    return {
        **meta,
        "format": DomFormat.TEXT.value,
        "selector": opts.selector,
        "text": full_text[: opts.max_chars],
        "total_chars": total_chars,
        "truncated": truncated,
    }


async def collect_page_dom(
    ctx: PageInspectContext,
    options: DomSnapshotOptions | None = None,
) -> dict[str, object]:
    """Capture DOM tree, HTML, or cleaned text from the active page via CDP."""
    opts = options or DomSnapshotOptions()
    url = ctx.page.url
    title = await ctx.page.title()
    meta: dict[str, object] = {
        "tab_id": ctx.tab_id,
        "url": url,
        "title": title,
        "browser_id": ctx.browser_id,
        "connection_id": ctx.connection_id,
    }

    doc_resp = await ctx.send_cdp("DOM.getDocument", {"depth": -1, "pierce": opts.pierce_shadow})
    root_node = _as_dict(doc_resp.get("root"))
    target_node = await _resolve_dom_target(ctx, root_node, opts)

    if opts.output_format is DomFormat.HTML:
        return await _collect_dom_html(ctx, target_node, opts, meta)
    if opts.output_format is DomFormat.TEXT:
        return _collect_dom_text(target_node, opts, meta)

    entry_node = _unwrap_document_root(target_node) if opts.selector is None else target_node
    snapshot_id = ctx.ref_registry.begin_snapshot(ctx.tab_id) if opts.assign_refs else None
    walk_state = _DomWalkState(ctx=ctx, options=opts, snapshot_id=snapshot_id)
    walked = _walk_dom_node(entry_node, 0, walk_state)
    root_payload = walked if isinstance(walked, dict) else None

    return {
        **meta,
        "format": DomFormat.TREE.value,
        "selector": opts.selector,
        "snapshot_id": snapshot_id,
        "ref_count": walk_state.ref_count,
        "node_count": walk_state.node_count,
        "truncated": walk_state.truncated,
        "root": root_payload,
    }


def _extract_ax_scalar(field_obj: object) -> object | None:
    if isinstance(field_obj, dict):
        return field_obj.get("value")
    return None


def _extract_ax_properties(raw_props: object) -> dict[str, object]:
    if not isinstance(raw_props, list):
        return {}
    props: dict[str, object] = {}
    for prop in raw_props:
        if not isinstance(prop, dict):
            continue
        name = _as_str(prop.get("name"))
        if not name or name not in KEEP_AX_PROPERTIES:
            continue
        val = _extract_ax_scalar(prop.get("value"))
        if val is None or val is False or val in {"", "none"}:
            continue
        props[name] = val
    return props


def _parse_ax_nodes(raw_nodes: list[dict[str, object]]) -> dict[str, _ParsedAxNode]:
    node_map: dict[str, _ParsedAxNode] = {}
    for raw in raw_nodes:
        raw_id = raw.get("nodeId")
        if raw_id is None:
            continue
        node_id = str(raw_id)
        role_val = _extract_ax_scalar(raw.get("role"))
        role = role_val if isinstance(role_val, str) and role_val else "unknown"
        name_val = _extract_ax_scalar(raw.get("name"))
        desc_val = _extract_ax_scalar(raw.get("description"))
        raw_child_ids = raw.get("childIds")
        child_ids = (
            tuple(str(cid) for cid in raw_child_ids if cid is not None)
            if isinstance(raw_child_ids, list)
            else ()
        )
        raw_parent = raw.get("parentId")
        node_map[node_id] = _ParsedAxNode(
            node_id=node_id,
            role=role,
            name=name_val if isinstance(name_val, str) and name_val else None,
            value=_extract_ax_scalar(raw.get("value")),
            description=desc_val if isinstance(desc_val, str) and desc_val else None,
            ignored=bool(raw.get("ignored", False)),
            backend_node_id=_as_int(raw.get("backendDOMNodeId")),
            properties=_extract_ax_properties(raw.get("properties")),
            child_ids=child_ids,
            parent_id=str(raw_parent) if raw_parent is not None else None,
        )
    return node_map


def _is_interactive_ax(node: _ParsedAxNode) -> bool:
    if node.role in INTERACTIVE_AX_ROLES:
        return True
    if node.properties.get("focusable") is True:
        return True
    return bool(node.properties.get("editable"))


def _is_collapsible_ax(node: _ParsedAxNode) -> bool:
    if node.role not in COLLAPSIBLE_AX_ROLES:
        return False
    return not (node.name or node.value is not None or node.description or node.properties)


def _ax_children(
    node: _ParsedAxNode,
    depth: int,
    parent_name: str | None,
    state: _AxBuildState,
) -> list[dict[str, object]]:
    children: list[dict[str, object]] = []
    for child_id in node.child_ids:
        children.extend(_build_ax_subtree(child_id, depth, parent_name, state))
    return children


def _build_ax_payload(node: _ParsedAxNode, state: _AxBuildState) -> dict[str, object]:
    payload: dict[str, object] = {"role": node.role}
    if (
        state.options.assign_refs
        and state.snapshot_id is not None
        and node.backend_node_id is not None
        and node.role not in NON_REF_AX_ROLES
    ):
        entry = state.ctx.ref_registry.register(
            state.ctx.tab_id,
            state.snapshot_id,
            ElementRefSpec(
                backend_node_id=node.backend_node_id,
                source="axtree",
                role=node.role,
                name=node.name,
                frame_id=state.options.frame_id,
            ),
        )
        payload["ref"] = entry.ref
        state.ref_count += 1

    optional_fields: dict[str, object] = {
        attr_key: attr_val
        for attr_key, attr_val in (
            ("name", node.name),
            ("value", node.value),
            ("description", node.description),
            ("backend_node_id", node.backend_node_id),
        )
        if attr_val is not None
    }
    payload.update(optional_fields)
    if node.properties:
        payload["properties"] = node.properties
    return payload


def _emit_ax_node(
    node: _ParsedAxNode,
    depth: int,
    state: _AxBuildState,
) -> list[dict[str, object]]:
    if state.node_count >= state.options.max_nodes:
        state.truncated = True
        return []
    state.node_count += 1

    payload = _build_ax_payload(node, state)
    max_depth = state.options.max_depth
    if max_depth is not None and depth >= max_depth:
        if node.child_ids:
            state.truncated = True
        return [payload]

    children = _ax_children(node, depth + 1, node.name, state)
    if children:
        payload["children"] = children
    return [payload]


def _should_skip_compact_ax(
    node: _ParsedAxNode,
    parent_name: str | None,
) -> tuple[bool, bool]:
    """Return (lift_children, drop_completely) under compact mode."""
    if node.ignored:
        return True, False
    if node.role == "StaticText" and parent_name and node.name == parent_name:
        return False, True
    if _is_collapsible_ax(node):
        return True, False
    return False, False


def _build_ax_subtree(
    node_id: str,
    depth: int,
    parent_name: str | None,
    state: _AxBuildState,
) -> list[dict[str, object]]:
    node = state.node_map.get(node_id)
    if node is None or node_id in state.visited:
        return []
    state.visited.add(node_id)

    if state.options.compact:
        lift_children, drop = _should_skip_compact_ax(node, parent_name)
        if drop:
            return []
        if lift_children:
            return _ax_children(node, depth, parent_name, state)

    if state.options.interactive_only and not _is_interactive_ax(node):
        if depth == 0 and node.role in ("RootWebArea", "WebArea"):
            return _emit_ax_node(node, depth, state)
        return _ax_children(node, depth, parent_name, state)

    return _emit_ax_node(node, depth, state)


def _find_ax_roots(node_map: dict[str, _ParsedAxNode]) -> list[str]:
    roots = [
        node.node_id
        for node in node_map.values()
        if node.parent_id is None or node.parent_id not in node_map
    ]
    if not roots and node_map:
        roots.append(next(iter(node_map)))
    return roots


async def collect_page_axtree(
    ctx: PageInspectContext,
    options: AxTreeOptions | None = None,
) -> dict[str, object]:
    """Capture and optionally compact the active page accessibility tree via CDP."""
    opts = options or AxTreeOptions()
    url = ctx.page.url
    title = await ctx.page.title()
    meta: dict[str, object] = {
        "tab_id": ctx.tab_id,
        "url": url,
        "title": title,
        "browser_id": ctx.browser_id,
        "connection_id": ctx.connection_id,
    }

    cdp_params: dict[str, object] = {}
    if opts.frame_id is not None:
        cdp_params["frameId"] = opts.frame_id
    if opts.raw and opts.max_depth is not None:
        cdp_params["depth"] = opts.max_depth

    ax_resp = await ctx.send_cdp("Accessibility.getFullAXTree", cdp_params)
    raw_nodes = _dict_items(ax_resp.get("nodes"))

    if opts.raw:
        sliced = raw_nodes[: opts.max_nodes]
        return {
            **meta,
            "snapshot_id": None,
            "compact": False,
            "interactive_only": opts.interactive_only,
            "raw": True,
            "frame_id": opts.frame_id,
            "ref_count": 0,
            "node_count": len(sliced),
            "total_raw_nodes": len(raw_nodes),
            "truncated": len(raw_nodes) > opts.max_nodes,
            "nodes": sliced,
        }

    node_map = _parse_ax_nodes(raw_nodes)
    snapshot_id = ctx.ref_registry.begin_snapshot(ctx.tab_id) if opts.assign_refs else None
    build_state = _AxBuildState(
        ctx=ctx,
        options=opts,
        node_map=node_map,
        snapshot_id=snapshot_id,
    )
    emitted: list[dict[str, object]] = []
    for root_id in _find_ax_roots(node_map):
        emitted.extend(_build_ax_subtree(root_id, 0, None, build_state))

    if len(emitted) == 1:
        root_payload: dict[str, object] | None = emitted[0]
    elif emitted:
        root_payload = {"role": "RootWebArea", "name": title, "children": emitted}
    else:
        root_payload = None

    return {
        **meta,
        "snapshot_id": snapshot_id,
        "compact": opts.compact,
        "interactive_only": opts.interactive_only,
        "raw": False,
        "frame_id": opts.frame_id,
        "ref_count": build_state.ref_count,
        "node_count": build_state.node_count,
        "total_raw_nodes": len(raw_nodes),
        "truncated": build_state.truncated,
        "root": root_payload,
    }
