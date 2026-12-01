# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""DOM snapshot collector (page.dom)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import ElementNotFoundError
from cloakbrowser_use.protocol.page import (
    DomFormat,
    DomSnapshotOptions,
)

if TYPE_CHECKING:
    from cloakbrowser_use.service.page_inspector.common import (
        PageInspectContext,
    )
from cloakbrowser_use.service.page_inspector.common import (
    _as_dict,
    _as_int,
    _as_str,
)
from cloakbrowser_use.service.page_inspector.dom_nodes import (
    _collect_text_pieces,
    _DomWalkState,
    _find_node_by_id,
    _join_text_pieces,
    _unwrap_document_root,
    _walk_dom_node,
)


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
