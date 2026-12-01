# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for page.state, page.dom, page.axtree, ElementRefRegistry, and CLI formatting."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import pytest
from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient, format_response
from cloakbrowser_use.protocol import (
    ActionRequest,
    ActionResponse,
    AxTreeOptions,
    DomFormat,
    DomSnapshotOptions,
    ElementNotFoundError,
    ErrorCode,
    SessionMode,
)
from cloakbrowser_use.service import BrowserService, DaemonServer
from cloakbrowser_use.service.driver import CloakBrowserConnection, ConnectionHandles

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


class _StubCDPSession:
    def __init__(self, *, fail_runtime: bool = False) -> None:
        self.fail_runtime = fail_runtime
        self.methods: list[str] = []

    async def send(
        self,
        method: str,
        _params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        self.methods.append(method)
        if method == "Runtime.evaluate" and self.fail_runtime:
            msg = "Restricted page"
            raise RuntimeError(msg)
        if method == "Runtime.evaluate":
            return {
                "result": {
                    "value": {
                        "ready_state": "interactive",
                        "visibility_state": "visible",
                        "has_focus": False,
                        "lang": "zh-CN",
                        "charset": "UTF-8",
                        "device_pixel_ratio": 1.5,
                        "inner_width": 1024,
                        "inner_height": 768,
                        "scroll_x": 0,
                        "scroll_y": 0,
                        "scroll_width": 1024,
                        "scroll_height": 768,
                        "active_element": None,
                    }
                }
            }
        return {}

    async def detach(self) -> None:
        return None


class _StubPageWithoutEvaluate:
    def __init__(self, context: _StubContext) -> None:
        self._context = context
        self.url = "https://stub.test"

    async def title(self) -> str:
        return "Stub"

    async def goto(self, url: str) -> None:
        self.url = url

    async def bring_to_front(self) -> None:
        return None

    async def close(self) -> None:
        if self in self._context.pages:
            self._context.pages.remove(self)

    def is_closed(self) -> bool:
        return False


class _StubContext:
    def __init__(self, cdp: _StubCDPSession) -> None:
        self._cdp = cdp
        self.pages: list[_StubPageWithoutEvaluate] = [_StubPageWithoutEvaluate(self)]

    async def new_page(self) -> _StubPageWithoutEvaluate:
        page = _StubPageWithoutEvaluate(self)
        self.pages.append(page)
        return page

    async def new_cdp_session(self, _page: _StubPageWithoutEvaluate) -> _StubCDPSession:
        return self._cdp

    async def close(self) -> None:
        self.pages.clear()


def test_cloakbrowser_connection_page_state_fallback_without_evaluate() -> None:
    """Verify CloakBrowserConnection falls back to Runtime.evaluate and degrades safely."""

    async def run() -> None:
        cdp_ok = _StubCDPSession(fail_runtime=False)
        conn_ok = CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_SHARED,
                browser_id="proc_stub",
                context=_StubContext(cdp_ok),
            )
        )
        state_ok = await conn_ok.page_state()
        assert state_ok["ready_state"] == "interactive"
        assert state_ok["viewport"]["width"] == EXPECTED_FALLBACK_WIDTH
        assert "Runtime.enable" not in cdp_ok.methods
        assert "Runtime.evaluate" in cdp_ok.methods

        cdp_fail = _StubCDPSession(fail_runtime=True)
        conn_fail = CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_SHARED,
                browser_id="proc_stub2",
                context=_StubContext(cdp_fail),
            )
        )
        state_fail = await conn_fail.page_state()
        assert state_fail["ready_state"] == "unknown"
        assert state_fail["viewport"]["width"] == 0

    asyncio.run(run())


def test_async_client_and_daemon_e2e_reuse_connection() -> None:
    """Verify AsyncAgentClient and DaemonServer execute page inspection on one connection."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def exercise() -> None:
        with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
            socket_path = Path(tmpdir) / "d.sock"
            server = DaemonServer(service=service, socket_path=socket_path)
            await server.start()
            try:
                async with AsyncAgentClient.connect(socket_path, auto_start=False) as client:
                    sess = client.session("e2e")
                    r_goto = await sess.goto("https://e2e.test")
                    r_state = await sess.page_state()
                    r_dom = await sess.page_dom()
                    r_ax = await sess.page_axtree()
                    assert r_goto.ok
                    assert r_state.ok
                    assert r_dom.ok
                    assert r_ax.ok
                    assert (
                        r_goto.meta["connection_id"]
                        == r_state.meta["connection_id"]
                        == r_dom.meta["connection_id"]
                        == r_ax.meta["connection_id"]
                    )
            finally:
                await server.stop()

    asyncio.run(exercise())


def test_formatter_outputs_for_page_inspection() -> None:
    """Verify concise formatter output for page.state, page.dom, and page.axtree."""
    req_dom = ActionRequest(action="page.dom", session_id="s1")
    resp_dom = ActionResponse.success(
        req_dom,
        data={
            "format": "tree",
            "snapshot_id": "snap_1",
            "ref_count": 1,
            "node_count": 2,
            "truncated": False,
            "root": {
                "tag": "main",
                "children": [
                    {
                        "tag": "button",
                        "ref": "e1",
                        "attributes": {"id": "go"},
                        "text": "Go",
                    }
                ],
            },
        },
        meta={"browser_id": "proc_1", "connection_id": "cdp_1", "tab_id": "t1"},
    )
    rendered_dom = format_response(resp_dom, as_json=False)
    assert "OK page.dom" in rendered_dom
    assert '[e1] <button id="go"> "Go"' in rendered_dom

    resp_text = ActionResponse.success(
        req_dom,
        data={"format": "text", "text": "Hello World", "total_chars": 11, "truncated": False},
    )
    assert "Hello World" in format_response(resp_text, as_json=False)

    req_ax = ActionRequest(action="page.axtree", session_id="s1")
    resp_ax = ActionResponse.success(
        req_ax,
        data={
            "snapshot_id": "snap_2",
            "ref_count": 1,
            "node_count": 2,
            "total_raw_nodes": 5,
            "compact": True,
            "truncated": False,
            "root": {
                "role": "RootWebArea",
                "name": "Home",
                "children": [
                    {
                        "ref": "e1",
                        "role": "link",
                        "name": "Docs",
                        "properties": {"focusable": True},
                    }
                ],
            },
        },
    )
    rendered_ax = format_response(resp_ax, as_json=False)
    assert '[e1] link "Docs" (focusable)' in rendered_ax
