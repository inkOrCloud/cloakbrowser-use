# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake browser driver and connection implementations for unit and daemon tests."""

from __future__ import annotations

import asyncio
import base64
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

from cloakbrowser_use.protocol.errors import (
    ElementNotFoundError,
    InvalidRequestError,
    TabNotFoundError,
)
from cloakbrowser_use.protocol.session import SessionMode, TabInfo
from cloakbrowser_use.service.dialog_manager import DialogManager
from cloakbrowser_use.service.element_refs import ElementRefRegistry
from cloakbrowser_use.service.page_inspector import (
    PageInspectContext,
    collect_page_axtree,
    collect_page_dom,
    collect_page_state,
)
from cloakbrowser_use.service.page_interactor import (
    PageInteractContext,
    interact_page_back,
    interact_page_check,
    interact_page_click,
    interact_page_dialog,
    interact_page_drag,
    interact_page_eval,
    interact_page_fill,
    interact_page_forward,
    interact_page_hover,
    interact_page_press,
    interact_page_reload,
    interact_page_screenshot,
    interact_page_scroll,
    interact_page_select,
    interact_page_type,
    interact_page_upload,
    interact_page_wait,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from cloakbrowser_use.protocol.interaction import (
        CheckOptions,
        ClickOptions,
        DialogOptions,
        DragOptions,
        EvalOptions,
        FillOptions,
        HoverOptions,
        PressOptions,
        ScreenshotOptions,
        ScrollOptions,
        SelectOptions,
        TypeOptions,
        UploadOptions,
        WaitOptions,
    )
    from cloakbrowser_use.protocol.page import (
        AxTreeOptions,
        DomSnapshotOptions,
        ElementRefEntry,
    )
    from cloakbrowser_use.protocol.session import ProcessKey, SessionConfig

_LONG_STYLE = "color: red; " * 25
_SUBMIT_BTN_NODE_ID = 9
_SEARCH_INPUT_NODE_ID = 15
_COUNTRY_SELECT_NODE_ID = 16
_AGREE_CHECKBOX_NODE_ID = 17
_HIDDEN_BTN_NODE_ID = 18
_POPUP_LINK_NODE_ID = 19
_NAV_LINK_NODE_ID = 20
_FILE_INPUT_NODE_ID = 21
_FAKE_PNG_BYTES = b"\x89PNG\r\n\x1a\nfake-png-bytes"
_FAKE_JPEG_BYTES = b"\xff\xd8\xff\xe0fake-jpeg-bytes"
_UNSET = object()
_LONG_EVAL_LEN = 65_000
_EVAL_SLEEP_S = 0.2
_SCROLL_WIDTH = 1280.0
_SCROLL_HEIGHT = 2000.0
_VIEWPORT_WIDTH = 1280
_VIEWPORT_HEIGHT = 720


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


def _extra_form_ax_nodes() -> list[dict[str, object]]:
    return [
        {
            "nodeId": "ax8",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "combobox"},
            "name": {"type": "computedString", "value": "Country"},
            "backendDOMNodeId": _COUNTRY_SELECT_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
        {
            "nodeId": "ax9",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "checkbox"},
            "name": {"type": "computedString", "value": "Agree"},
            "backendDOMNodeId": _AGREE_CHECKBOX_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
        {
            "nodeId": "ax10",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "button"},
            "name": {"type": "computedString", "value": "Hidden"},
            "backendDOMNodeId": _HIDDEN_BTN_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
        {
            "nodeId": "ax11",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "button"},
            "name": {"type": "computedString", "value": "Choose File"},
            "backendDOMNodeId": _FILE_INPUT_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
    ]


class FakeDialog:
    """Fake Playwright-compatible JavaScript dialog for testing `page.dialog`."""

    def __init__(
        self,
        dialog_type: str,
        message: str,
        default_value: str = "",
    ) -> None:
        """Initialize a fake JS dialog."""
        self.type = dialog_type
        self.message = message
        self.default_value = default_value
        self.accepted = False
        self.dismissed = False
        self.prompt_text: str | None = None

    async def accept(self, prompt_text: str = "") -> None:
        """Record dialog acceptance and optional prompt response."""
        self.accepted = True
        self.prompt_text = prompt_text

    async def dismiss(self) -> None:
        """Record dialog dismissal."""
        self.dismissed = True


class _FakeLocator:
    def __init__(self, page: FakePage, selector: str) -> None:
        self._page = page
        self._selector = selector

    async def screenshot(self, **kwargs: object) -> bytes:
        if self._selector not in self._page.selector_to_node:
            msg = f"Selector not found: {self._selector}"
            raise RuntimeError(msg)
        image_type = str(kwargs.get("type", "png"))
        return _FAKE_JPEG_BYTES if image_type == "jpeg" else _FAKE_PNG_BYTES

    async def evaluate(
        self,
        expression: str,
        arg: object = _UNSET,
        *,
        timeout: int = 10000,
    ) -> object:
        """Evaluate synthetic JS expression against the fake located element."""
        _ = timeout
        node_id = self._page.selector_to_node.get(self._selector)
        if node_id is None:
            msg = f"Selector not found: {self._selector}"
            raise RuntimeError(msg)
        return await self._page.run_synthetic_eval(expression, arg, node_id=node_id)


class ElementNotStableError(RuntimeError):
    """Fake CloakBrowser stability error used to test retry logic."""


class FakeMouse:
    """Fake async mouse recording pointer events and updating fake page state."""

    def __init__(self, page: FakePage) -> None:
        """Bind fake mouse to a FakePage."""
        self._page = page
        self.events: list[tuple[str, dict[str, object]]] = []

    async def move(self, x: float, y: float) -> None:
        """Record a mouse move event."""
        self.events.append(("move", {"x": x, "y": y}))
        self._page.hover_point = (x, y)

    async def click(
        self,
        x: float,
        y: float,
        *,
        button: str = "left",
        click_count: int = 1,
    ) -> None:
        """Record a mouse click and invoke any matching fake element hook."""
        self.events.append(
            ("click", {"x": x, "y": y, "button": button, "click_count": click_count})
        )
        self._page.handle_point_click(x, y)

    async def down(self, *, button: str = "left") -> None:
        """Record a mouse down event."""
        self.events.append(("down", {"button": button}))

    async def up(self, *, button: str = "left") -> None:
        """Record a mouse up event."""
        self.events.append(("up", {"button": button}))

    async def wheel(self, delta_x: float, delta_y: float) -> None:
        """Record a wheel event and adjust FakePage scroll offsets."""
        self.events.append(("wheel", {"delta_x": delta_x, "delta_y": delta_y}))
        max_y = _SCROLL_HEIGHT - _VIEWPORT_HEIGHT
        max_x = 0.0
        self._page.scroll_x = max(0.0, min(max_x, self._page.scroll_x + delta_x))
        self._page.scroll_y = max(0.0, min(max_y, self._page.scroll_y + delta_y))


class FakeKeyboard:
    """Fake async keyboard recording keystrokes and mutating focused input state."""

    def __init__(self, page: FakePage) -> None:
        """Bind fake keyboard to a FakePage."""
        self._page = page
        self.events: list[tuple[str, dict[str, object]]] = []
        self._select_all_armed = False

    async def type(self, text: str, *, delay: int | None = None) -> None:
        """Record text typing and append/replace text in the active input."""
        self.events.append(("type", {"text": text, "delay": delay}))
        target_id = self._page.focused_backend_node_id
        if target_id is not None:
            prev = self._page.input_values.get(target_id, "")
            self._page.input_values[target_id] = f"{prev}{text}"

    async def press(self, key: str) -> None:
        """Record key press and simulate select-all/backspace/enter shortcuts."""
        self.events.append(("press", {"key": key}))
        if key in {"Control+a", "Meta+a"}:
            self._select_all_armed = True
            return
        if key == "Backspace" and self._select_all_armed:
            self._select_all_armed = False
            if self._page.focused_backend_node_id is not None:
                self._page.input_values[self._page.focused_backend_node_id] = ""
            return
        self._select_all_armed = False
        if key == "Enter":
            self._page.submitted_count += 1

    async def down(self, key: str) -> None:
        """Record key down."""
        self.events.append(("down", {"key": key}))

    async def up(self, key: str) -> None:
        """Record key up."""
        self.events.append(("up", {"key": key}))


class FakePage:
    """Fake page tracking navigation history, DOM/AXTree snapshots, and interactions."""

    def __init__(self, url: str = "about:blank", title: str = "") -> None:
        """Initialize a fake page."""
        self._url = url
        self._title = title
        self._closed = False
        self._history: list[tuple[str, str]] = [(url, title)]
        self._history_index = 0
        self.bring_to_front_count = 0
        self.ready_state = "complete"
        self.visibility_state = "visible"
        self.has_focus = True
        self.lang = "en"
        self.charset = "UTF-8"
        self.last_ax_frame_id: str | None = None
        self.scroll_x = 0.0
        self.scroll_y = 120.0
        self.body_text = "Submit Hello World"
        self.mouse = FakeMouse(self)
        self.keyboard = FakeKeyboard(self)
        self.hover_point: tuple[float, float] | None = None
        self.focused_backend_node_id: int | None = _SEARCH_INPUT_NODE_ID
        self.submitted_count = 0
        self.include_form_ax_nodes = False
        self.fail_unstable_count = 0
        self.popup_spawner: Callable[[str], FakePage] | None = None
        self.selector_clicks: list[dict[str, object]] = []
        self.selector_hovers: list[str] = []
        self.input_values: dict[int, str] = {_SEARCH_INPUT_NODE_ID: "initial"}
        self.checkbox_states: dict[int, bool] = {_AGREE_CHECKBOX_NODE_ID: False}
        self.disabled_nodes: set[int] = set()
        self.detached_nodes: set[int] = set()
        self.select_options: dict[int, list[dict[str, str]]] = {
            _COUNTRY_SELECT_NODE_ID: [
                {"value": "us", "label": "United States"},
                {"value": "cn", "label": "Beijing"},
                {"value": "jp", "label": "Tokyo"},
            ]
        }
        self.selected_values: dict[int, list[str]] = {_COUNTRY_SELECT_NODE_ID: ["us"]}
        self.node_quads: dict[int, list[float]] = {
            7: [100.0, 60.0, 400.0, 60.0, 400.0, 100.0, 100.0, 100.0],
            _SUBMIT_BTN_NODE_ID: [100.0, 200.0, 220.0, 200.0, 220.0, 240.0, 100.0, 240.0],
            13: [100.0, 260.0, 220.0, 260.0, 220.0, 300.0, 100.0, 300.0],
            _SEARCH_INPUT_NODE_ID: [100.0, 120.0, 300.0, 120.0, 300.0, 150.0, 100.0, 150.0],
            _COUNTRY_SELECT_NODE_ID: [100.0, 320.0, 260.0, 320.0, 260.0, 350.0, 100.0, 350.0],
            _AGREE_CHECKBOX_NODE_ID: [100.0, 380.0, 120.0, 380.0, 120.0, 400.0, 100.0, 400.0],
            _HIDDEN_BTN_NODE_ID: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            _POPUP_LINK_NODE_ID: [350.0, 200.0, 450.0, 200.0, 450.0, 230.0, 350.0, 230.0],
            _NAV_LINK_NODE_ID: [350.0, 250.0, 450.0, 250.0, 450.0, 280.0, 350.0, 280.0],
            _FILE_INPUT_NODE_ID: [100.0, 420.0, 260.0, 420.0, 260.0, 450.0, 100.0, 450.0],
        }
        self.selector_to_node: dict[str, int] = {
            "#app": 6,
            "#submit-btn": _SUBMIT_BTN_NODE_ID,
            "#search": _SEARCH_INPUT_NODE_ID,
            "#country": _COUNTRY_SELECT_NODE_ID,
            "#agree": _AGREE_CHECKBOX_NODE_ID,
            "#hidden-btn": _HIDDEN_BTN_NODE_ID,
            "#popup-link": _POPUP_LINK_NODE_ID,
            "#nav-link": _NAV_LINK_NODE_ID,
            "#file-input": _FILE_INPUT_NODE_ID,
        }
        self.file_input_nodes: set[int] = {_FILE_INPUT_NODE_ID}
        self.uploaded_files: dict[int, list[str]] = {}
        self.screenshot_calls: list[dict[str, object]] = []
        self.cdp_dialog_calls: list[dict[str, object]] = []
        self.dialog_listeners: list[Callable[[FakeDialog], None]] = []
        self.wait_ready_selectors: set[str] = {"#app", "#submit-btn", "#search", "#country"}
        self.nav_target_url: str | None = None

    def enable_form_ax_nodes(self) -> None:
        """Include form controls (#country, #agree, #hidden-btn, #file-input) in AXTree."""
        self.include_form_ax_nodes = True

    def on(self, event: str, handler: Callable[[FakeDialog], None]) -> None:
        """Register an event listener (supporting 'dialog' for FakeDialog emission)."""
        if event == "dialog":
            self.dialog_listeners.append(handler)

    def emit_dialog(
        self,
        dialog_type: str = "confirm",
        message: str = "Proceed?",
        default_value: str = "",
    ) -> FakeDialog:
        """Emit a FakeDialog event to registered dialog listeners."""
        dialog = FakeDialog(dialog_type, message, default_value)
        for listener in list(self.dialog_listeners):
            listener(dialog)
        return dialog

    def locator(self, selector: str) -> _FakeLocator:
        """Return a minimal fake locator supporting screenshot()."""
        return _FakeLocator(self, selector)

    async def screenshot(self, **kwargs: object) -> bytes:
        """Record a page.screenshot() invocation and return deterministic image bytes."""
        self.screenshot_calls.append(dict(kwargs))
        image_type = str(kwargs.get("type", "png"))
        return _FAKE_JPEG_BYTES if image_type == "jpeg" else _FAKE_PNG_BYTES

    async def set_input_files(
        self,
        selector: str,
        files: list[str],
        **kwargs: object,
    ) -> None:
        """Attach files to a fake file input selector."""
        _ = kwargs
        node_id = self._maybe_raise_stability_or_missing(selector, force=True)
        if node_id not in self.file_input_nodes:
            msg = f"Element '{selector}' is not a file input."
            raise RuntimeError(msg)
        self.uploaded_files[node_id] = list(files)

    @property
    def url(self) -> str:
        """Return current page URL."""
        return self._url

    async def title(self) -> str:
        """Return current page title."""
        return self._title

    async def goto(self, url: str) -> object:
        """Update current URL, synthetic page title, and navigation history."""
        title = f"Title for {url}"
        self._url = url
        self._title = title
        self._history = [*self._history[: self._history_index + 1], (url, title)]
        self._history_index = len(self._history) - 1
        return {"url": url}

    async def go_back(self) -> object | None:
        """Step back in fake navigation history if possible."""
        if self._history_index <= 0:
            return None
        self._history_index -= 1
        self._url, self._title = self._history[self._history_index]
        return {"url": self._url}

    async def go_forward(self) -> object | None:
        """Step forward in fake navigation history if possible."""
        if self._history_index >= len(self._history) - 1:
            return None
        self._history_index += 1
        self._url, self._title = self._history[self._history_index]
        return {"url": self._url}

    async def reload(self) -> object:
        """Reload the current fake page."""
        return {"url": self._url}

    async def bring_to_front(self) -> None:
        """Record bringing this fake page to front."""
        self.bring_to_front_count += 1

    async def close(self) -> None:
        """Mark the fake page as closed."""
        self._closed = True

    def is_closed(self) -> bool:
        """Return whether the fake page is closed."""
        return self._closed

    def handle_point_click(self, x: float, y: float) -> None:
        """Update fake DOM state or trigger hooks when a point falls inside a fake node."""
        for node_id, quad in self.node_quads.items():
            xs = quad[0::2]
            ys = quad[1::2]
            if min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys) and max(xs) > min(xs):
                self._activate_node_click(node_id)
                return

    def _activate_node_click(self, node_id: int) -> None:
        if node_id == _SEARCH_INPUT_NODE_ID:
            self.focused_backend_node_id = _SEARCH_INPUT_NODE_ID
        elif node_id == _AGREE_CHECKBOX_NODE_ID:
            self.checkbox_states[node_id] = not self.checkbox_states.get(node_id, False)
        elif node_id == _POPUP_LINK_NODE_ID and self.popup_spawner is not None:
            self.popup_spawner("https://popup.test")
        elif node_id == _NAV_LINK_NODE_ID or (
            node_id == _SUBMIT_BTN_NODE_ID and self.nav_target_url is not None
        ):
            target = self.nav_target_url or "https://navigated.test"
            self._url = target
            self._title = f"Title for {target}"
            self._history.append((self._url, self._title))
            self._history_index = len(self._history) - 1

    def _maybe_raise_stability_or_missing(self, selector: str, *, force: bool) -> int:
        node_id = self.selector_to_node.get(selector)
        if node_id is None:
            msg = f"Selector not found: {selector}"
            raise RuntimeError(msg)
        if not force and self.fail_unstable_count > 0:
            self.fail_unstable_count -= 1
            msg = f"Element {selector} position is still changing"
            raise ElementNotStableError(msg)
        return node_id

    async def click(self, selector: str, **kwargs: object) -> None:
        """Simulate Playwright/CloakBrowser selector click."""
        force = bool(kwargs.get("force", False))
        node_id = self._maybe_raise_stability_or_missing(selector, force=force)
        raw_mods = kwargs.get("modifiers")
        modifiers = list(raw_mods) if isinstance(raw_mods, list) else []
        self.selector_clicks.append(
            {
                "selector": selector,
                "button": str(kwargs.get("button", "left")),
                "click_count": kwargs.get("click_count", 1),
                "modifiers": modifiers,
                "force": force,
            }
        )
        self._activate_node_click(node_id)

    async def dblclick(
        self,
        selector: str,
        *,
        force: bool = False,
        timeout: int = 10000,
    ) -> None:
        """Simulate double click by delegating to click with click_count=2."""
        await self.click(selector, click_count=2, force=force, timeout=timeout)

    async def hover(
        self,
        selector: str,
        *,
        force: bool = False,
        timeout: int = 10000,
    ) -> None:
        """Simulate Playwright/CloakBrowser selector hover."""
        _ = timeout
        node_id = self._maybe_raise_stability_or_missing(selector, force=force)
        self.selector_hovers.append(selector)
        quad = self.node_quads.get(node_id)
        if quad:
            self.hover_point = ((min(quad[0::2]) + max(quad[0::2])) / 2.0, min(quad[1::2]))

    async def fill(
        self,
        selector: str,
        value: str,
        *,
        force: bool = False,
        timeout: int = 10000,
    ) -> None:
        """Simulate Playwright/CloakBrowser selector fill."""
        _ = timeout
        node_id = self._maybe_raise_stability_or_missing(selector, force=force)
        self.focused_backend_node_id = node_id
        self.input_values[node_id] = value

    async def press(
        self,
        selector: str,
        key: str,
        *,
        timeout: int = 10000,
    ) -> None:
        """Simulate Playwright/CloakBrowser selector press."""
        _ = timeout
        node_id = self._maybe_raise_stability_or_missing(selector, force=False)
        self.focused_backend_node_id = node_id
        await self.keyboard.press(key)

    async def select_option(
        self,
        selector: str,
        value: list[str] | str | None = None,
        *,
        label: list[str] | None = None,
        index: list[int] | None = None,
        timeout: int = 10000,
    ) -> list[str]:
        """Simulate Playwright select_option for a fake <select> node."""
        _ = timeout
        node_id = self._maybe_raise_stability_or_missing(selector, force=False)
        return self._apply_select(
            node_id,
            values=[value] if isinstance(value, str) else list(value or []),
            labels=list(label or []),
            indexes=list(index or []),
        )["selected_list"]

    async def is_checked(self, selector: str, *, timeout: int = 10000) -> bool:
        """Return checked state for fake checkbox selector."""
        _ = timeout
        node_id = self._maybe_raise_stability_or_missing(selector, force=True)
        return self.checkbox_states.get(node_id, False)

    async def check(
        self,
        selector: str,
        *,
        force: bool = False,
        timeout: int = 10000,
    ) -> None:
        """Set fake checkbox state to checked."""
        _ = timeout
        node_id = self._maybe_raise_stability_or_missing(selector, force=force)
        self.checkbox_states[node_id] = True

    async def uncheck(
        self,
        selector: str,
        *,
        force: bool = False,
        timeout: int = 10000,
    ) -> None:
        """Set fake checkbox state to unchecked."""
        _ = timeout
        node_id = self._maybe_raise_stability_or_missing(selector, force=force)
        self.checkbox_states[node_id] = False

    async def wait_for_selector(
        self,
        selector: str,
        *,
        state: str = "visible",
        timeout: int = 10000,
    ) -> None:
        """Wait for or reject a fake selector based on wait_ready_selectors."""
        _ = timeout
        present = selector in self.wait_ready_selectors
        want_present = state in {"visible", "attached"}
        if present != want_present:
            msg = f"Waiting for selector '{selector}' ({state}) timed out"
            raise TimeoutError(msg)

    async def wait_for_load_state(self, state: str, *, timeout: int = 10000) -> None:
        """Validate fake ready_state against requested load state."""
        _ = timeout
        if state in {"load", "networkidle"} and self.ready_state != "complete":
            msg = f"Load state '{state}' timed out"
            raise TimeoutError(msg)

    async def evaluate(self, expression: str, arg: object = _UNSET) -> object:
        """Evaluate synthetic scrollTo, readyState, innerText, or test JS expressions."""
        if "window.scrollTo(0, 0)" in expression:
            self.scroll_y = 0.0
            return True
        if "window.scrollTo(" in expression and "scrollHeight" in expression:
            self.scroll_y = _SCROLL_HEIGHT - _VIEWPORT_HEIGHT
            return True
        if expression.strip() == "() => document.readyState":
            return self.ready_state
        if expression.strip() == "() => (document.body && document.body.innerText) || ''":
            return self.body_text
        if "documentElement" in expression and "readyState" in expression:
            return {
                "ready_state": self.ready_state,
                "visibility_state": self.visibility_state,
                "has_focus": self.has_focus,
                "lang": self.lang,
                "charset": self.charset,
                "device_pixel_ratio": 2.0,
                "inner_width": _VIEWPORT_WIDTH,
                "inner_height": _VIEWPORT_HEIGHT,
                "scroll_x": self.scroll_x,
                "scroll_y": self.scroll_y,
                "scroll_width": _SCROLL_WIDTH,
                "scroll_height": _SCROLL_HEIGHT,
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
        return await self.run_synthetic_eval(expression, arg)

    async def run_synthetic_eval(
        self,
        expression: str,
        arg: object = _UNSET,
        *,
        node_id: int | None = None,
    ) -> object:
        """Execute synthetic JS evaluation rules for unit/CLI tests."""
        if "sleep:" in expression:
            await asyncio.sleep(_EVAL_SLEEP_S)
            return "slept"
        return self._eval_sync_js(expression, arg, node_id=node_id)

    def _eval_sync_js(
        self,
        expression: str,
        arg: object = _UNSET,
        *,
        node_id: int | None = None,
    ) -> object:
        if "throw:" in expression:
            msg = "ReferenceError: boom"
            raise RuntimeError(msg)
        result: object = {"expression": expression, "node_id": node_id}
        if "non_serializable" in expression:
            result = object()
        elif "nav:" in expression:
            target = expression.split("nav:", 1)[1].strip(" ;'\")")
            self._url = target
            self._title = f"Title for {target}"
            result = target
        elif "long-65k" in expression:
            result = "x" * _LONG_EVAL_LEN
        elif "echo" in expression:
            result = {"echo": None if arg is _UNSET else arg, "has_arg": arg is not _UNSET}
        elif "el.text" in expression or "innerText" in expression:
            result = "Submit" if node_id == _SUBMIT_BTN_NODE_ID else f"node-{node_id}"
        elif "el.tagName" in expression:
            result = "BUTTON" if node_id == _SUBMIT_BTN_NODE_ID else "INPUT"
        elif "document.title" in expression:
            result = self._title
        elif "location.href" in expression:
            result = self._url
        return result

    def _apply_select(
        self,
        node_id: int,
        *,
        values: list[str],
        labels: list[str],
        indexes: list[int],
    ) -> dict[str, object]:
        opts = self.select_options.get(node_id)
        if opts is None:
            return {"ok": False, "reason": "Target element is not a <select> element."}
        chosen: list[str] = []
        for idx, opt in enumerate(opts):
            if opt["value"] in values or opt["label"] in labels or idx in indexes:
                chosen.append(opt["value"])
        if not chosen:
            return {"ok": False, "reason": "No matching <option> found in <select>."}
        self.selected_values[node_id] = [chosen[0]]
        return {"ok": True, "selected": [chosen[0]], "selected_list": [chosen[0]]}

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

    def _resolve_cdp_node_box(self, method: str, node_id: int) -> dict[str, object]:
        quad = self.node_quads.get(node_id)
        if method == "DOM.getContentQuads":
            return {"quads": [quad]} if quad is not None else {"quads": []}
        return {"model": {"content": quad}} if quad is not None else {}

    def _inspect_dom_interaction_cdp(
        self,
        method: str,
        params: dict[str, object] | None,
    ) -> dict[str, object] | None:
        raw_params = params or {}
        node_id = raw_params.get("backendNodeId") or raw_params.get("nodeId")
        if isinstance(node_id, int) and node_id in self.detached_nodes:
            msg = f"Could not find node {node_id}"
            raise RuntimeError(msg)

        response: dict[str, object] | None = None
        if method == "DOM.scrollIntoViewIfNeeded":
            if isinstance(node_id, int) and node_id not in self.node_quads:
                msg = f"Could not find node {node_id}"
                raise RuntimeError(msg)
            response = {}
        elif method in {"DOM.getContentQuads", "DOM.getBoxModel"} and isinstance(node_id, int):
            response = self._resolve_cdp_node_box(method, node_id)
        elif method == "DOM.focus" and isinstance(node_id, int):
            self.focused_backend_node_id = node_id
            response = {}
        elif method == "DOM.resolveNode" and isinstance(node_id, int):
            response = {"object": {"objectId": f"obj_{node_id}"}}
        elif method == "DOM.setFileInputFiles":
            response = self._handle_fake_set_file_input_files(raw_params)
        elif method == "Runtime.callFunctionOn":
            response = self._handle_fake_call_function_on(raw_params)
        return response

    def _handle_fake_set_file_input_files(self, params: dict[str, object]) -> dict[str, object]:
        target_id = params.get("backendNodeId") or params.get("nodeId")
        if not isinstance(target_id, int) or target_id not in self.node_quads:
            msg = f"Could not find node {target_id}"
            raise RuntimeError(msg)
        if target_id not in self.file_input_nodes:
            msg = f"Node {target_id} is not a file input element."
            raise RuntimeError(msg)
        raw_files = params.get("files")
        files = [str(f) for f in raw_files] if isinstance(raw_files, list) else []
        self.uploaded_files[target_id] = files
        return {}

    def _handle_fake_call_function_on(self, params: dict[str, object]) -> dict[str, object]:
        object_id = str(params.get("objectId", ""))
        node_id = int(object_id.removeprefix("obj_")) if object_id.startswith("obj_") else 0
        fn_decl = str(params.get("functionDeclaration", ""))
        if "aria-checked" in fn_decl:
            if node_id not in self.checkbox_states:
                return {"result": {"value": {"actionable": False, "checked": None}}}
            return {
                "result": {
                    "value": {
                        "actionable": node_id not in self.disabled_nodes,
                        "checked": self.checkbox_states[node_id],
                    }
                }
            }
        if "__target = this" in fn_decl:
            return self._eval_cdp_expression(fn_decl, params.get("arguments"), node_id=node_id)
        raw_args = params.get("arguments")
        criteria = (
            raw_args[0].get("value")
            if isinstance(raw_args, list) and raw_args and isinstance(raw_args[0], dict)
            else {}
        )
        crit_map = criteria if isinstance(criteria, dict) else {}
        outcome = self._apply_select(
            node_id,
            values=[str(v) for v in crit_map.get("values", [])],
            labels=[str(lb) for lb in crit_map.get("labels", [])],
            indexes=[int(ix) for ix in crit_map.get("indexes", [])],
        )
        return {
            "result": {
                "value": {
                    "ok": outcome["ok"],
                    "selected": outcome.get("selected"),
                    "reason": outcome.get("reason"),
                }
            }
        }

    def _eval_cdp_expression(
        self,
        expression: str,
        raw_args: object = None,
        *,
        node_id: int | None = None,
    ) -> dict[str, object]:
        if "throw:" in expression:
            return {
                "exceptionDetails": {
                    "text": "Uncaught",
                    "exception": {"description": "ReferenceError: boom"},
                }
            }
        if "undefined_result" in expression:
            return {"result": {"type": "undefined"}}
        if "non_serializable" in expression:
            return {"result": {"type": "object", "description": "Window"}}
        arg: object = _UNSET
        if isinstance(raw_args, list) and raw_args and isinstance(raw_args[0], dict):
            arg = raw_args[0].get("value")
        val = self._eval_sync_js(expression, arg, node_id=node_id)
        return {"result": {"type": type(val).__name__, "value": val}}

    def _inspect_page_action_cdp(
        self,
        method: str,
        params: dict[str, object] | None,
    ) -> dict[str, object] | None:
        raw_params = params or {}
        if method == "Page.captureScreenshot":
            fmt = str(raw_params.get("format", "png"))
            raw_bytes = _FAKE_JPEG_BYTES if fmt == "jpeg" else _FAKE_PNG_BYTES
            self.screenshot_calls.append(dict(raw_params))
            return {"data": base64.b64encode(raw_bytes).decode("ascii")}
        if method == "Page.handleJavaScriptDialog":
            self.cdp_dialog_calls.append(dict(raw_params))
            return {}
        if method == "Runtime.evaluate":
            return self._eval_cdp_expression(str(raw_params.get("expression", "")))
        return None

    def inspect_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Serve synthetic CDP responses for page inspection and interaction actions."""
        interaction_result = self._inspect_dom_interaction_cdp(method, params)
        if interaction_result is not None:
            return interaction_result
        page_action_result = self._inspect_page_action_cdp(method, params)
        if page_action_result is not None:
            return page_action_result

        result: dict[str, object] = {}
        if method == "Page.getLayoutMetrics":
            result = {
                "cssVisualViewport": {
                    "clientWidth": _VIEWPORT_WIDTH,
                    "clientHeight": _VIEWPORT_HEIGHT,
                    "pageX": self.scroll_x,
                    "pageY": self.scroll_y,
                    "scale": 1,
                },
                "cssContentSize": {"width": _SCROLL_WIDTH, "height": _SCROLL_HEIGHT},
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
            result = {"nodeId": self.selector_to_node.get(str(selector), 0)}
        elif method == "DOM.getOuterHTML":
            result = self._inspect_outer_html(params)
        elif method == "Accessibility.getFullAXTree":
            frame_id = (params or {}).get("frameId")
            self.last_ax_frame_id = str(frame_id) if frame_id is not None else None
            nodes = _default_ax_nodes(self._title or self._url)
            if self.include_form_ax_nodes:
                nodes = [*nodes, *_extra_form_ax_nodes()]
                nodes[0]["childIds"] = [*list(nodes[0]["childIds"]), "ax8", "ax9", "ax10", "ax11"]
            result = {"nodes": nodes}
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
        self._pending_popups: list[FakePage] = []
        self._tab_history: list[str] = []
        self._active_tab_id: str | None = None
        self._next_tab_seq = 1
        self._ref_registry = ElementRefRegistry()
        self._dialog_manager = DialogManager()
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
        page.popup_spawner = self.spawn_popup_page
        self._tabs[tab_id] = page
        self._dialog_manager.attach_page(tab_id, page)
        if self._active_tab_id is not None:
            self._tab_history.insert(0, tab_id)
        else:
            self._tab_history.append(tab_id)
        return tab_id

    def spawn_popup_page(self, url: str = "https://popup.test") -> FakePage:
        """Append an untracked popup FakePage (not yet registered in _tabs)."""
        page = FakePage(url=url, title=f"Title for {url}")
        self._pending_popups.append(page)
        return page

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

    def _snapshot_page_ids(self) -> set[int]:
        return {id(page) for page in self._tabs.values()}

    async def _sync_new_tabs(self, before_ids: set[int]) -> list[str]:
        new_tabs: list[str] = []
        while self._pending_popups:
            popup = self._pending_popups.pop(0)
            tab_id = self._register_page(popup)
            if id(popup) not in before_ids:
                new_tabs.append(tab_id)
        return new_tabs

    async def _interact_context(self) -> PageInteractContext:
        tab_id, page = self._ensure_tab()
        return PageInteractContext(
            tab_id=tab_id,
            page=page,
            send_cdp=self._dispatch_inspect_cdp,
            ref_registry=self._ref_registry,
            snapshot_page_ids=self._snapshot_page_ids,
            sync_new_tabs=self._sync_new_tabs,
            browser_id=self._browser_id,
            connection_id=self._connection_id,
            dialog_manager=self._dialog_manager,
        )

    async def page_click(self, options: ClickOptions) -> dict[str, object]:
        """Click an element ref, selector, or coordinates on the active fake tab."""
        return await interact_page_click(await self._interact_context(), options)

    async def page_hover(self, options: HoverOptions) -> dict[str, object]:
        """Hover over an element ref, selector, or coordinates on the active fake tab."""
        return await interact_page_hover(await self._interact_context(), options)

    async def page_scroll(self, options: ScrollOptions | None = None) -> dict[str, object]:
        """Scroll the active fake tab, container, or element into view."""
        return await interact_page_scroll(await self._interact_context(), options)

    async def page_fill(self, options: FillOptions) -> dict[str, object]:
        """Fill an input element on the active fake tab."""
        return await interact_page_fill(await self._interact_context(), options)

    async def page_type(self, options: TypeOptions) -> dict[str, object]:
        """Type text on the active fake tab."""
        return await interact_page_type(await self._interact_context(), options)

    async def page_press(self, options: PressOptions) -> dict[str, object]:
        """Press a keyboard key on the active fake tab."""
        return await interact_page_press(await self._interact_context(), options)

    async def page_select(self, options: SelectOptions) -> dict[str, object]:
        """Select option(s) inside a fake <select> element."""
        return await interact_page_select(await self._interact_context(), options)

    async def page_check(self, options: CheckOptions) -> dict[str, object]:
        """Check a fake checkbox element."""
        return await interact_page_check(await self._interact_context(), options)

    async def page_uncheck(self, options: CheckOptions) -> dict[str, object]:
        """Uncheck a fake checkbox element."""
        uncheck_options = replace(options, checked=False) if options.checked else options
        return await interact_page_check(await self._interact_context(), uncheck_options)

    async def page_back(self) -> dict[str, object]:
        """Navigate back in history on the active fake tab."""
        return await interact_page_back(await self._interact_context())

    async def page_forward(self) -> dict[str, object]:
        """Navigate forward in history on the active fake tab."""
        return await interact_page_forward(await self._interact_context())

    async def page_reload(self) -> dict[str, object]:
        """Reload the active fake tab."""
        return await interact_page_reload(await self._interact_context())

    async def page_wait(self, options: WaitOptions) -> dict[str, object]:
        """Wait on the active fake tab."""
        return await interact_page_wait(await self._interact_context(), options)

    async def page_screenshot(self, options: ScreenshotOptions | None = None) -> dict[str, object]:
        """Capture a screenshot from the active fake tab."""
        return await interact_page_screenshot(await self._interact_context(), options)

    async def page_upload(self, options: UploadOptions) -> dict[str, object]:
        """Attach local files to a file input on the active fake tab."""
        return await interact_page_upload(await self._interact_context(), options)

    async def page_drag(self, options: DragOptions) -> dict[str, object]:
        """Drag from a source target to a destination target on the active fake tab."""
        return await interact_page_drag(await self._interact_context(), options)

    async def page_dialog(self, options: DialogOptions | None = None) -> dict[str, object]:
        """Inspect, accept, dismiss, or arm handling for fake JS dialogs."""
        return await interact_page_dialog(await self._interact_context(), options)

    async def page_eval(self, options: EvalOptions) -> dict[str, object]:
        """Evaluate JavaScript expression or function on the active fake tab."""
        return await interact_page_eval(await self._interact_context(), options)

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
        self._dialog_manager.clear_tab(target_id)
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
        """Mark the fake connection as closed and clear all refs and dialog state."""
        self._ref_registry.clear_all()
        self._dialog_manager.clear_all()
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
