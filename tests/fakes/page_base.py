# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake page base: state, navigation, and point-click handling."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.fakes.constants import (
    _AGREE_CHECKBOX_NODE_ID,
    _COUNTRY_SELECT_NODE_ID,
    _FAKE_JPEG_BYTES,
    _FAKE_PNG_BYTES,
    _FILE_INPUT_NODE_ID,
    _HIDDEN_BTN_NODE_ID,
    _NAV_LINK_NODE_ID,
    _POPUP_LINK_NODE_ID,
    _SEARCH_INPUT_NODE_ID,
    _SUBMIT_BTN_NODE_ID,
)
from tests.fakes.devices import (
    FakeDialog,
    FakeKeyboard,
    FakeMouse,
    _FakeLocator,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from tests.fakes.page import FakePage


class FakePageBase:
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
        self.covered_nodes: dict[int, str] = {}
        self.cover_checks_left: dict[int, int] = {}
        self.hit_test_calls: list[int] = []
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
