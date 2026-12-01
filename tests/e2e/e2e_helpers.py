# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared helpers for browser E2E tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol import ElementTarget, EvalOptions

if TYPE_CHECKING:
    from cloakbrowser_use.interaction import SessionProxy
    from cloakbrowser_use.protocol import ActionResponse

SHORT_TIMEOUT_MS = 1_500


def sel(css: str) -> ElementTarget:
    """Build a CSS-selector element target."""
    return ElementTarget(selector=css)


def ref(name: str) -> ElementTarget:
    """Build an element-ref target such as ``e3``."""
    return ElementTarget(ref=name)


def expect_ok(resp: ActionResponse) -> dict[str, object]:
    """Assert a response succeeded and return its data payload."""
    assert resp.ok, f"{resp.action} failed: {resp.error}"
    assert resp.data is not None
    return resp.data


def evaluate(sess: SessionProxy, expression: str) -> object:
    """Evaluate a JS expression on the active page and return the result value."""
    data = expect_ok(sess.page_eval(EvalOptions(expression=expression)))
    return data["result"]


def element_text(sess: SessionProxy, css: str) -> object:
    """Return the ``textContent`` of the first element matching ``css``."""
    return evaluate(sess, f"document.querySelector({css!r}).textContent")


def find_node(node: dict[str, object], **attrs: object) -> dict[str, object] | None:
    """Depth-first search a snapshot tree for the first node matching all attrs."""
    if all(node.get(key) == value for key, value in attrs.items()):
        return node
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            found = find_node(child, **attrs)
            if found is not None:
                return found
    return None


def ref_of(tree_data: dict[str, object], **attrs: object) -> str:
    """Return the element ref of the first snapshot node matching attrs."""
    root = tree_data["root"]
    assert isinstance(root, dict)
    node = find_node(root, **attrs)
    assert node is not None, f"no node matching {attrs}"
    value = node.get("ref")
    assert isinstance(value, str), f"node {attrs} has no ref"
    return value


def eventually(sess: SessionProxy, condition: str, timeout_ms: int = 3_000) -> bool:
    """Poll a JS condition in the page until it is truthy or the timeout elapses.

    Humanized scrolling is animated, so scroll offsets settle shortly after the
    action returns.
    """
    script = (
        "new Promise((resolve) => {"
        f" const deadline = Date.now() + {timeout_ms};"
        " (function poll() {"
        f"  if ({condition}) {{ resolve(true); }}"
        "  else if (Date.now() > deadline) { resolve(false); }"
        "  else { setTimeout(poll, 50); }"
        " })();"
        "})"
    )
    return evaluate(sess, script) is True
