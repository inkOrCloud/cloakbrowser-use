# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake page selector-based interaction methods."""

from __future__ import annotations

from tests.fakes.devices import (
    ElementNotStableError,
)
from tests.fakes.page_base import FakePageBase


class FakePageActionsMixin(FakePageBase):
    """Selector click, hover, fill, press, select, check, and wait fakes."""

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
