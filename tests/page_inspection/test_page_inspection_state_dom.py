# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for page.state and page.dom."""

from __future__ import annotations

from tests.fakes import FakeBrowserDriver
from tests.page_inspection.inspection_helpers import (
    EXPECTED_ATTR_TRUNCATED_LEN,
    EXPECTED_FRAME_COUNT,
    EXPECTED_HTML_SLICE,
    EXPECTED_MAX_DOM_NODES,
    EXPECTED_TEXT_SLICE,
    EXPECTED_VIEWPORT_WIDTH,
    _collect_tags,
    _find_dom_node,
)

from cloakbrowser_use.interaction import AgentClient
from cloakbrowser_use.protocol import (
    DomFormat,
    DomSnapshotOptions,
    ErrorCode,
)
from cloakbrowser_use.service import BrowserService


def test_page_state_returns_metrics_frames_and_active_element() -> None:
    """Verify page.state returns viewport, scroll flags, frame tree, and active element."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("state")
        sess.goto("https://state.test")
        resp = sess.page_state()

    assert resp.ok
    assert resp.data is not None
    assert resp.data["url"] == "https://state.test"
    assert resp.data["ready_state"] == "complete"
    assert resp.data["visibility_state"] == "visible"
    assert resp.data["has_focus"] is True
    assert resp.data["viewport"]["width"] == EXPECTED_VIEWPORT_WIDTH
    assert resp.data["scroll"]["at_top"] is False
    assert resp.data["scroll"]["at_bottom"] is False
    assert len(resp.data["frames"]) == EXPECTED_FRAME_COUNT
    assert resp.data["active_element"]["tag"] == "input"
    assert resp.data["active_element"]["is_editable"] is True


def test_page_dom_tree_shadow_and_truncation() -> None:
    """Verify page.dom tree output, script filtering, shadow piercing, and truncation."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("dom-tree")
        sess.goto("https://dom.test")

        tree_resp = sess.page_dom()
        assert tree_resp.ok
        assert tree_resp.data is not None
        root = tree_resp.data["root"]
        assert isinstance(root, dict)
        tags = _collect_tags(root)
        assert "script" not in tags
        assert "custom-widget" in tags

        widget = _find_dom_node(root, "custom-widget")
        assert widget is not None
        shadow_children = widget["children"]
        assert isinstance(shadow_children, list)
        assert shadow_children[0]["shadow_root"] == "open"
        assert shadow_children[0]["tag"] == "button"
        assert "ref" in shadow_children[0]

        main_node = _find_dom_node(root, "main")
        assert main_node is not None
        assert len(main_node["attributes"]["data-style"]) == EXPECTED_ATTR_TRUNCATED_LEN

        no_shadow = sess.page_dom(DomSnapshotOptions(pierce_shadow=False, include_attributes=False))
        assert no_shadow.ok
        assert no_shadow.data is not None
        no_shadow_widget = _find_dom_node(no_shadow.data["root"], "custom-widget")
        assert no_shadow_widget is not None
        assert "children" not in no_shadow_widget
        no_attr_main = _find_dom_node(no_shadow.data["root"], "main")
        assert no_attr_main is not None
        assert "attributes" not in no_attr_main

        capped = sess.page_dom(DomSnapshotOptions(max_nodes=EXPECTED_MAX_DOM_NODES, max_depth=1))
        assert capped.ok
        assert capped.data is not None
        assert capped.data["truncated"] is True
        assert capped.data["node_count"] == EXPECTED_MAX_DOM_NODES


def test_page_dom_selector_html_and_text() -> None:
    """Verify page.dom selector scoping, HTML/text formats, and missing selector errors."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("dom-modes")
        sess.goto("https://dom.test")

        scoped = sess.page_dom(DomSnapshotOptions(selector="#submit-btn"))
        assert scoped.ok
        assert scoped.data is not None
        assert scoped.data["root"]["tag"] == "button"
        assert scoped.data["root"]["text"] == "Submit"

        html_resp = sess.page_dom(
            DomSnapshotOptions(
                output_format=DomFormat.HTML,
                selector="#submit-btn",
                max_chars=EXPECTED_HTML_SLICE,
            )
        )
        assert html_resp.ok
        assert html_resp.data is not None
        assert html_resp.data["truncated"] is True
        assert len(html_resp.data["html"]) == EXPECTED_HTML_SLICE

        text_resp = sess.page_dom(
            DomSnapshotOptions(output_format=DomFormat.TEXT, max_chars=EXPECTED_TEXT_SLICE)
        )
        assert text_resp.ok
        assert text_resp.data is not None
        assert text_resp.data["truncated"] is True
        assert len(text_resp.data["text"]) == EXPECTED_TEXT_SLICE

        missing = sess.page_dom(DomSnapshotOptions(selector="#does-not-exist"))
        assert not missing.ok
        assert missing.error is not None
        assert missing.error.code is ErrorCode.ELEMENT_NOT_FOUND
