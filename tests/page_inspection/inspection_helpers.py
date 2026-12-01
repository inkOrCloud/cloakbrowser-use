# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared constants and tree helpers for page inspection tests."""

from __future__ import annotations

EXPECTED_VIEWPORT_WIDTH = 1280
EXPECTED_FALLBACK_WIDTH = 1024
EXPECTED_FRAME_COUNT = 2
EXPECTED_ATTR_TRUNCATED_LEN = 203
EXPECTED_HTML_SLICE = 24
EXPECTED_TEXT_SLICE = 12
EXPECTED_MAX_DOM_NODES = 2
EXPECTED_MAX_AX_NODES = 2
EXPECTED_SUBMIT_BACKEND_NODE_ID = 9


def _collect_tags(node: dict[str, object]) -> list[str]:
    tags: list[str] = []
    tag = node.get("tag")
    if isinstance(tag, str):
        tags.append(tag)
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                tags.extend(_collect_tags(child))
    return tags


def _collect_ax_roles(node: dict[str, object]) -> list[str]:
    roles: list[str] = []
    role = node.get("role")
    if isinstance(role, str):
        roles.append(role)
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                roles.extend(_collect_ax_roles(child))
    return roles


def _find_dom_node(node: dict[str, object], tag: str) -> dict[str, object] | None:
    if node.get("tag") == tag:
        return node
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                found = _find_dom_node(child, tag)
                if found is not None:
                    return found
    return None
