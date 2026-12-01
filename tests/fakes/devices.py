# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake dialogs, locators, mouse, and keyboard devices."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.fakes.constants import (
    _FAKE_JPEG_BYTES,
    _FAKE_PNG_BYTES,
    _SCROLL_HEIGHT,
    _UNSET,
    _VIEWPORT_HEIGHT,
)

if TYPE_CHECKING:
    from tests.fakes.page import FakePage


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
