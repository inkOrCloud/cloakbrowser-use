# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""DOM tree walking helpers for page.dom snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.service.element_refs import ElementRefSpec

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.page import (
        DomSnapshotOptions,
    )
    from cloakbrowser_use.service.page_inspector.common import (
        PageInspectContext,
    )
from cloakbrowser_use.service.page_inspector.common import (
    _as_dict,
    _as_int,
    _as_str,
    _dict_items,
    _normalize_whitespace,
    _truncate_text,
)
from cloakbrowser_use.service.page_inspector.constants import (
    BLOCK_DOM_TAGS,
    DOM_NODE_TYPE_DOCUMENT,
    DOM_NODE_TYPE_ELEMENT,
    DOM_NODE_TYPE_TEXT,
    MAX_ATTR_VALUE_LEN,
    NON_REF_DOM_TAGS,
    PAIR_STRIDE,
    SKIP_DOM_TAGS,
)


@dataclass
class _DomWalkState:
    ctx: PageInspectContext
    options: DomSnapshotOptions
    snapshot_id: str | None
    node_count: int = 0
    ref_count: int = 0
    truncated: bool = False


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
