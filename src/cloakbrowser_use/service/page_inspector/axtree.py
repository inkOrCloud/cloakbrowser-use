# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Accessibility tree collector (page.axtree)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.page import (
    AxTreeOptions,
)
from cloakbrowser_use.service.element_refs import ElementRefSpec

if TYPE_CHECKING:
    from cloakbrowser_use.service.page_inspector.common import (
        PageInspectContext,
    )
from cloakbrowser_use.service.page_inspector.common import (
    _as_int,
    _as_str,
    _dict_items,
)
from cloakbrowser_use.service.page_inspector.constants import (
    COLLAPSIBLE_AX_ROLES,
    INTERACTIVE_AX_ROLES,
    KEEP_AX_PROPERTIES,
    NON_REF_AX_ROLES,
)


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
