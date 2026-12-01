# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake connection page-level delegation."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from tests.fakes.connection_base import FakeBrowserConnectionBase

from cloakbrowser_use.service.page_interactor import (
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


class FakeConnectionPagesMixin(FakeBrowserConnectionBase):
    """Delegation of page inspection and interaction to service executors."""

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
