# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake browser driver and connection implementations for unit and daemon tests."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from cloakbrowser_use.protocol.errors import (
    ElementNotFoundError,
    InvalidRequestError,
    TabNotFoundError,
)
from cloakbrowser_use.protocol.session import SessionMode, TabInfo
from cloakbrowser_use.service.element_refs import ElementRefRegistry
from cloakbrowser_use.service.page_inspector import (
    PageInspectContext,
    collect_page_axtree,
    collect_page_dom,
    collect_page_state,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.page import (
        AxTreeOptions,
        DomSnapshotOptions,
        ElementRefEntry,
    )
    from cloakbrowser_use.protocol.session import ProcessKey, SessionConfig

_LONG_STYLE = "color: red; " * 25
_SUBMIT_BTN_NODE_ID = 9


def _default_dom_document(url: str, title: str) -> dict[str, object]:
    return {
        "nodeId": 1,
        "nodeType": 9,
        "nodeName": "#document",
        "children": [
            {
                "nodeId": 2,
                "backendNodeId": 2,
                "nodeType": 1,
                "nodeName": "HTML",
                "localName": "html",
                "children": [
                    {
                        "nodeId": 3,
                        "backendNodeId": 3,
                        "nodeType": 1,
                        "nodeName": "BODY",
                        "localName": "body",
                        "children": [
                            {
                                "nodeId": 4,
                                "backendNodeId": 4,
                                "nodeType": 1,
                                "nodeName": "SCRIPT",
                                "localName": "script",
                                "children": [
                                    {"nodeId": 5, "nodeType": 3, "nodeValue": "console.log(1);"}
                                ],
                            },
                            {
                                "nodeId": 6,
                                "backendNodeId": 6,
                                "nodeType": 1,
                                "nodeName": "MAIN",
                                "localName": "main",
                                "attributes": ["id", "app", "data-style", _LONG_STYLE],
                                "children": [
                                    {
                                        "nodeId": 7,
                                        "backendNodeId": 7,
                                        "nodeType": 1,
                                        "nodeName": "H1",
                                        "localName": "h1",
                                        "children": [
                                            {
                                                "nodeId": 8,
                                                "nodeType": 3,
                                                "nodeValue": title or url,
                                            }
                                        ],
                                    },
                                    {
                                        "nodeId": 9,
                                        "backendNodeId": 9,
                                        "nodeType": 1,
                                        "nodeName": "BUTTON",
                                        "localName": "button",
                                        "attributes": ["id", "submit-btn", "type", "button"],
                                        "children": [
                                            {"nodeId": 10, "nodeType": 3, "nodeValue": "Submit"}
                                        ],
                                    },
                                ],
                            },
                            {
                                "nodeId": 11,
                                "backendNodeId": 11,
                                "nodeType": 1,
                                "nodeName": "CUSTOM-WIDGET",
                                "localName": "custom-widget",
                                "shadowRoots": [
                                    {
                                        "nodeId": 12,
                                        "nodeType": 11,
                                        "shadowRootType": "open",
                                        "children": [
                                            {
                                                "nodeId": 13,
                                                "backendNodeId": 13,
                                                "nodeType": 1,
                                                "nodeName": "BUTTON",
                                                "localName": "button",
                                                "attributes": ["class", "shadow-btn"],
                                                "children": [
                                                    {
                                                        "nodeId": 14,
                                                        "nodeType": 3,
                                                        "nodeValue": "Shadow Action",
                                                    }
                                                ],
                                            }
                                        ],
                                    }
                                ],
                            },
                        ],
                    }
                ],
            }
        ],
    }


def _default_ax_nodes(title: str) -> list[dict[str, object]]:
    return [
        {
            "nodeId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "RootWebArea"},
            "name": {"type": "computedString", "value": title},
            "backendDOMNodeId": 1,
            "childIds": ["ax2", "ax3", "ax6"],
        },
        {
            "nodeId": "ax2",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "heading"},
            "name": {"type": "computedString", "value": title},
            "backendDOMNodeId": 7,
            "properties": [{"name": "level", "value": {"type": "integer", "value": 1}}],
            "childIds": [],
        },
        {
            "nodeId": "ax3",
            "parentId": "ax1",
            "ignored": True,
            "role": {"type": "role", "value": "generic"},
            "childIds": ["ax4"],
        },
        {
            "nodeId": "ax4",
            "parentId": "ax3",
            "ignored": False,
            "role": {"type": "role", "value": "button"},
            "name": {"type": "computedString", "value": "Submit"},
            "backendDOMNodeId": 9,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
                {"name": "disabled", "value": {"type": "booleanOrUndefined", "value": False}},
            ],
            "childIds": ["ax5"],
        },
        {
            "nodeId": "ax5",
            "parentId": "ax4",
            "ignored": False,
            "role": {"type": "role", "value": "StaticText"},
            "name": {"type": "computedString", "value": "Submit"},
            "childIds": [],
        },
        {
            "nodeId": "ax6",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "generic"},
            "childIds": ["ax7"],
        },
        {
            "nodeId": "ax7",
            "parentId": "ax6",
            "ignored": False,
            "role": {"type": "role", "value": "textbox"},
            "name": {"type": "computedString", "value": "Search"},
            "backendDOMNodeId": 15,
            "properties": [
                {"name": "editable", "value": {"type": "string", "value": "plaintext"}},
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
    ]


class FakePage:
    """Minimal fake page tracking URL, title, focus count, closed state, and snapshots."""

    def __init__(self, url: str = "about:blank", title: str = "") -> None:
        """Initialize a fake page."""
        self._url = url
        self._title = title
        self._closed = False
        self.bring_to_front_count = 0
        self.ready_state = "complete"
        self.visibility_state = "visible"
        self.has_focus = True
        self.lang = "en"
        self.charset = "UTF-8"
        self.last_ax_frame_id: str | None = None

    @property
    def url(self) -> str:
        """Return current page URL."""
        return self._url

    async def title(self) -> str:
        """Return current page title."""
        return self._title

    async def goto(self, url: str) -> object:
        """Update current URL and synthetic page title."""
        self._url = url
        self._title = f"Title for {url}"
        return None

    async def bring_to_front(self) -> None:
        """Record bringing this fake page to front."""
        self.bring_to_front_count += 1

    async def close(self) -> None:
        """Mark the fake page as closed."""
        self._closed = True

    def is_closed(self) -> bool:
        """Return whether the fake page is closed."""
        return self._closed

    async def evaluate(self, _expression: str) -> dict[str, object]:
        """Return synthetic document and activeElement state for `page.state`."""
        return {
            "ready_state": self.ready_state,
            "visibility_state": self.visibility_state,
            "has_focus": self.has_focus,
            "lang": self.lang,
            "charset": self.charset,
            "device_pixel_ratio": 2.0,
            "inner_width": 1280,
            "inner_height": 720,
            "scroll_x": 0,
            "scroll_y": 120,
            "scroll_width": 1280,
            "scroll_height": 2000,
            "active_element": {
                "tag": "input",
                "id": "search",
                "name": "q",
                "role": "searchbox",
                "type": "text",
                "is_editable": True,
                "text": None,
            },
        }

    def _inspect_outer_html(self, params: dict[str, object] | None) -> dict[str, object]:
        node_id = (params or {}).get("nodeId")
        if node_id == _SUBMIT_BTN_NODE_ID:
            return {"outerHTML": '<button id="submit-btn" type="button">Submit</button>'}
        return {
            "outerHTML": (
                f'<html><body><main id="app"><h1>{self._title or self._url}</h1>'
                '<button id="submit-btn" type="button">Submit</button></main></body></html>'
            )
        }

    def inspect_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Serve synthetic CDP responses for page inspection actions."""
        result: dict[str, object] = {}
        if method == "Page.getLayoutMetrics":
            result = {
                "cssVisualViewport": {
                    "clientWidth": 1280,
                    "clientHeight": 720,
                    "pageX": 0,
                    "pageY": 120,
                    "scale": 1,
                },
                "cssContentSize": {"width": 1280, "height": 2000},
            }
        elif method == "Page.getFrameTree":
            result = {
                "frameTree": {
                    "frame": {"id": "F1", "url": self._url, "name": ""},
                    "childFrames": [
                        {
                            "frame": {
                                "id": "F2",
                                "url": "https://frame.test/embed",
                                "name": "embed",
                            },
                            "childFrames": [],
                        }
                    ],
                }
            }
        elif method == "DOM.getDocument":
            result = {"root": _default_dom_document(self._url, self._title)}
        elif method == "DOM.querySelector":
            selector = (params or {}).get("selector")
            node_map = {"#app": 6, "#submit-btn": _SUBMIT_BTN_NODE_ID}
            result = {"nodeId": node_map.get(str(selector), 0)}
        elif method == "DOM.getOuterHTML":
            result = self._inspect_outer_html(params)
        elif method == "Accessibility.getFullAXTree":
            frame_id = (params or {}).get("frameId")
            self.last_ax_frame_id = str(frame_id) if frame_id is not None else None
            result = {"nodes": _default_ax_nodes(self._title or self._url)}
        return result


class FakeBrowserConnection:
    """Fake persistent CDP connection supporting multi-tab state and page inspection."""

    def __init__(self, config: SessionConfig, *, browser_id: str) -> None:
        """Initialize a fake connection for the given SessionConfig."""
        self.config = config
        self._browser_id = browser_id
        self._connection_id = f"cdp_fake_{uuid4().hex[:8]}"
        self._mode = config.mode
        self._tabs: dict[str, FakePage] = {}
        self._tab_history: list[str] = []
        self._active_tab_id: str | None = None
        self._next_tab_seq = 1
        self._ref_registry = ElementRefRegistry()
        self.cdp_calls: list[tuple[str, dict[str, object] | None]] = []
        self.closed = False
        self.browser_closed = False

    @property
    def browser_id(self) -> str:
        """Return the fake browser process identifier."""
        return self._browser_id

    @property
    def connection_id(self) -> str:
        """Return the unique fake CDP connection identifier."""
        return self._connection_id

    @property
    def mode(self) -> SessionMode:
        """Return the configured session mode."""
        return self._mode

    @property
    def active_tab_id(self) -> str | None:
        """Return the active tab identifier, if initialized."""
        return self._active_tab_id

    def _register_page(self, page: FakePage) -> str:
        tab_id = f"t{self._next_tab_seq}"
        self._next_tab_seq += 1
        self._tabs[tab_id] = page
        if self._active_tab_id is not None:
            self._tab_history.insert(0, tab_id)
        else:
            self._tab_history.append(tab_id)
        return tab_id

    def _set_active(self, tab_id: str) -> None:
        self._active_tab_id = tab_id
        if tab_id in self._tab_history:
            self._tab_history.remove(tab_id)
        self._tab_history.append(tab_id)

    def _ensure_tab(self) -> tuple[str, FakePage]:
        if self._active_tab_id is not None and self._active_tab_id in self._tabs:
            return self._active_tab_id, self._tabs[self._active_tab_id]
        tab_id = self._register_page(FakePage())
        self._set_active(tab_id)
        return tab_id, self._tabs[tab_id]

    async def active_page(self) -> FakePage:
        """Return the active fake page, creating t1 if needed."""
        _, page = self._ensure_tab()
        return page

    def tab_page(self, tab_id: str) -> FakePage:
        """Return the FakePage registered for tab_id."""
        return self._tabs[tab_id]

    async def goto(self, url: str) -> dict[str, object]:
        """Navigate the active fake tab, clear its refs, and return metadata."""
        tab_id, page = self._ensure_tab()
        self._ref_registry.clear_tab(tab_id)
        await page.goto(url)
        return {
            "tab_id": tab_id,
            "url": page.url,
            "title": await page.title(),
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

    async def page_info(self) -> dict[str, object]:
        """Return the active fake tab URL, title, and identifiers."""
        tab_id, page = self._ensure_tab()
        return {
            "tab_id": tab_id,
            "url": page.url,
            "title": await page.title(),
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

    async def _dispatch_inspect_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        _, page = self._ensure_tab()
        self.cdp_calls.append((method, params))
        return page.inspect_cdp(method, params)

    async def _inspect_context(self) -> PageInspectContext:
        tab_id, page = self._ensure_tab()
        return PageInspectContext(
            tab_id=tab_id,
            page=page,
            send_cdp=self._dispatch_inspect_cdp,
            ref_registry=self._ref_registry,
            browser_id=self._browser_id,
            connection_id=self._connection_id,
        )

    async def page_state(self) -> dict[str, object]:
        """Collect synthetic page state for the active fake tab."""
        return await collect_page_state(await self._inspect_context())

    async def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
    ) -> dict[str, object]:
        """Collect synthetic DOM snapshot for the active fake tab."""
        return await collect_page_dom(await self._inspect_context(), options)

    async def page_axtree(
        self,
        options: AxTreeOptions | None = None,
    ) -> dict[str, object]:
        """Collect synthetic accessibility tree for the active fake tab."""
        return await collect_page_axtree(await self._inspect_context(), options)

    def resolve_ref(self, ref: str) -> ElementRefEntry:
        """Resolve an element ref from the active fake tab's latest snapshot."""
        if self._active_tab_id is None:
            raise ElementNotFoundError(ref)
        return self._ref_registry.resolve(self._active_tab_id, ref)

    async def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Record a CDP invocation and return a synthetic response payload."""
        self._ensure_tab()
        self.cdp_calls.append((method, params))
        return {
            "echo_method": method,
            "echo_params": params if params is not None else {},
            "tab_id": self._active_tab_id,
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

    async def list_tabs(self) -> list[TabInfo]:
        """Return ordered TabInfo snapshots for all fake tabs."""
        return [
            TabInfo(
                tab_id=tab_id,
                url=page.url,
                title=await page.title(),
                active=tab_id == self._active_tab_id,
                index=index,
            )
            for index, (tab_id, page) in enumerate(self._tabs.items())
        ]

    async def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
    ) -> TabInfo:
        """Create a new fake tab and optionally activate it."""
        prev_page = self._tabs.get(self._active_tab_id) if self._active_tab_id else None
        page = FakePage()
        tab_id = self._register_page(page)
        if url is not None:
            await page.goto(url)
        if activate or prev_page is None:
            self._set_active(tab_id)
            await page.bring_to_front()
        else:
            await prev_page.bring_to_front()
        index = list(self._tabs).index(tab_id)
        return TabInfo(
            tab_id=tab_id,
            url=page.url,
            title=await page.title(),
            active=tab_id == self._active_tab_id,
            index=index,
        )

    async def switch_tab(self, tab_id: str) -> TabInfo:
        """Switch active tab to tab_id."""
        if tab_id not in self._tabs:
            raise TabNotFoundError(tab_id)
        self._set_active(tab_id)
        page = self._tabs[tab_id]
        await page.bring_to_front()
        index = list(self._tabs).index(tab_id)
        return TabInfo(
            tab_id=tab_id,
            url=page.url,
            title=await page.title(),
            active=True,
            index=index,
        )

    async def close_tab(self, tab_id: str | None = None) -> dict[str, object]:
        """Close a fake tab while protecting the last tab."""
        if len(self._tabs) <= 1:
            msg = "Cannot close the last remaining tab in a session; use session.close instead."
            raise InvalidRequestError(msg, details={"tab_id": tab_id or self._active_tab_id})

        target_id = tab_id if tab_id is not None else self._active_tab_id
        if target_id is None or target_id not in self._tabs:
            raise TabNotFoundError(str(target_id))

        page = self._tabs.pop(target_id)
        self._ref_registry.clear_tab(target_id)
        if target_id in self._tab_history:
            self._tab_history.remove(target_id)
        await page.close()

        if self._active_tab_id == target_id:
            next_id = next(
                (tid for tid in reversed(self._tab_history) if tid in self._tabs),
                next(iter(self._tabs)),
            )
            self._set_active(next_id)
            await self._tabs[next_id].bring_to_front()

        return {
            "closed_tab_id": target_id,
            "active_tab_id": self._active_tab_id,
            "remaining_count": len(self._tabs),
        }

    async def close(self) -> None:
        """Mark the fake connection as closed and clear all refs."""
        self._ref_registry.clear_all()
        self.closed = True
        if self._mode is SessionMode.LAUNCH_ISOLATED:
            self.browser_closed = True


class FakeBrowserDriver:
    """Fake BrowserDriver modeling shared vs isolated Chromium processes."""

    def __init__(self) -> None:
        """Initialize an empty list of created fake connections and shared pool."""
        self.connections: list[FakeBrowserConnection] = []
        self.shared_browsers: dict[ProcessKey, str] = {}
        self.launched_browser_ids: list[str] = []
        self.closed_shared_browsers: set[str] = set()
        self.shutdown_called = False

    async def connect(self, config: SessionConfig) -> FakeBrowserConnection:
        """Validate config and create a FakeBrowserConnection."""
        config.validate()
        if config.mode is SessionMode.LAUNCH_SHARED:
            key = config.process_key()
            browser_id = self.shared_browsers.get(key)
            if browser_id is None:
                browser_id = f"proc_shared_{uuid4().hex[:8]}"
                self.shared_browsers[key] = browser_id
                self.launched_browser_ids.append(browser_id)
        elif config.mode is SessionMode.LAUNCH_ISOLATED:
            browser_id = f"proc_iso_{uuid4().hex[:8]}"
            self.launched_browser_ids.append(browser_id)
        else:
            browser_id = f"ext_cdp_{uuid4().hex[:8]}"

        conn = FakeBrowserConnection(config, browser_id=browser_id)
        self.connections.append(conn)
        return conn

    async def shutdown(self) -> None:
        """Close all fake shared Chromium processes."""
        self.shutdown_called = True
        self.closed_shared_browsers.update(self.shared_browsers.values())
        self.shared_browsers.clear()
