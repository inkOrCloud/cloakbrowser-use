# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for page.axtree and ElementRefRegistry."""

from __future__ import annotations

import pytest
from tests.fakes import FakeBrowserDriver
from tests.page_inspection.inspection_helpers import (
    EXPECTED_MAX_AX_NODES,
    EXPECTED_SUBMIT_BACKEND_NODE_ID,
    _collect_ax_roles,
)

from cloakbrowser_use.interaction import AgentClient
from cloakbrowser_use.protocol import (
    AxTreeOptions,
    ElementNotFoundError,
)
from cloakbrowser_use.service import BrowserService


def test_page_axtree_compaction_interactive_raw_and_limits() -> None:
    """Verify page.axtree compaction, interactive filtering, raw mode, and limits."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("ax")
        sess.goto("https://ax.test")

        compact_resp = sess.page_axtree()
        assert compact_resp.ok
        assert compact_resp.data is not None
        root = compact_resp.data["root"]
        assert isinstance(root, dict)
        roles = _collect_ax_roles(root)
        # Ignored wrapper and collapsible generic nodes lift; duplicate StaticText drops.
        assert "generic" not in roles
        assert "StaticText" not in roles
        assert "heading" in roles
        assert "button" in roles
        assert "textbox" in roles

        button_node = next(c for c in root["children"] if c["role"] == "button")
        assert button_node["properties"] == {"focusable": True}
        assert button_node["ref"].startswith("e")

        interactive_resp = sess.page_axtree(AxTreeOptions(interactive_only=True))
        assert interactive_resp.ok
        assert interactive_resp.data is not None
        interactive_roles = _collect_ax_roles(interactive_resp.data["root"])
        assert "heading" not in interactive_roles
        assert "button" in interactive_roles
        assert "textbox" in interactive_roles

        non_compact = sess.page_axtree(AxTreeOptions(compact=False, assign_refs=False))
        assert non_compact.ok
        assert non_compact.data is not None
        assert non_compact.data["ref_count"] == 0
        assert "generic" in _collect_ax_roles(non_compact.data["root"])

        capped = sess.page_axtree(AxTreeOptions(max_nodes=EXPECTED_MAX_AX_NODES, frame_id="F2"))
        assert capped.ok
        assert capped.data is not None
        assert capped.data["truncated"] is True
        assert capped.data["node_count"] == EXPECTED_MAX_AX_NODES
        assert driver.connections[0].tab_page("t1").last_ax_frame_id == "F2"

        raw_resp = sess.page_axtree(AxTreeOptions(raw=True, max_nodes=EXPECTED_MAX_AX_NODES))
        assert raw_resp.ok
        assert raw_resp.data is not None
        assert raw_resp.data["raw"] is True
        assert raw_resp.data["truncated"] is True
        assert len(raw_resp.data["nodes"]) == EXPECTED_MAX_AX_NODES


def test_element_ref_registry_resolution_and_invalidation() -> None:
    """Verify ref assignment, @eN resolution, and invalidation on goto/close_tab/close."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("refs")
        sess.goto("https://refs.test")
        ax_resp = sess.page_axtree(AxTreeOptions(interactive_only=True))
        assert ax_resp.ok
        conn = driver.connections[0]

        entry = conn.resolve_ref("e1")
        assert conn.resolve_ref("@e1") == entry
        assert entry.role == "button"
        assert entry.backend_node_id == EXPECTED_SUBMIT_BACKEND_NODE_ID

        with pytest.raises(ElementNotFoundError):
            conn.resolve_ref("e999")

        # Navigating clears current tab's refs.
        sess.goto("https://refs2.test")
        with pytest.raises(ElementNotFoundError):
            conn.resolve_ref("e1")

        # Creating and closing a tab clears that tab's refs without corrupting remaining tabs.
        sess.page_axtree()
        sess.create_tab("https://tab2.test")
        sess.page_axtree()
        assert conn.resolve_ref("e1").tab_id == "t2"
        sess.close_tab("t2")
        assert conn.resolve_ref("e1").tab_id == "t1"
