# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Async page action methods for AsyncAgentClient."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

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
    from cloakbrowser_use.protocol.messages import ActionResponse
    from cloakbrowser_use.protocol.page import AxTreeOptions, DomSnapshotOptions


class AsyncPageMixin:
    """Page navigation, inspection, and interaction actions."""

    if TYPE_CHECKING:

        async def execute(
            self,
            action: str,
            *,
            session_id: str | None = ...,
            params: dict[str, object] | None = ...,
            timeout_ms: int = ...,
        ) -> ActionResponse:
            """Send an action to the service."""

    async def goto(
        self,
        url: str,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Navigate the session's active page to a URL."""
        return await self.execute("page.goto", session_id=session_id, params={"url": url})

    async def page_info(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Return the active page's URL and title."""
        return await self.execute("page.info", session_id=session_id)

    async def page_state(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Return active page runtime state, viewport, scroll, frames, and focus."""
        return await self.execute("page.state", session_id=session_id)

    async def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Capture DOM tree, HTML, or cleaned text from the active page."""
        params = options.to_dict() if options is not None else {}
        return await self.execute("page.dom", session_id=session_id, params=params)

    async def page_axtree(
        self,
        options: AxTreeOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Capture and compact the accessibility tree of the active page."""
        params = options.to_dict() if options is not None else {}
        return await self.execute("page.axtree", session_id=session_id, params=params)

    async def page_click(
        self,
        options: ClickOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Click an element ref, CSS selector, or viewport coordinates."""
        return await self.execute("page.click", session_id=session_id, params=options.to_dict())

    async def page_hover(
        self,
        options: HoverOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Hover over an element ref, CSS selector, or viewport coordinates."""
        return await self.execute("page.hover", session_id=session_id, params=options.to_dict())

    async def page_scroll(
        self,
        options: ScrollOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Scroll the active page, container, or element into view."""
        params = options.to_dict() if options is not None else {}
        return await self.execute("page.scroll", session_id=session_id, params=params)

    async def page_fill(
        self,
        options: FillOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Focus and fill an input element by ref or CSS selector."""
        return await self.execute("page.fill", session_id=session_id, params=options.to_dict())

    async def page_type(
        self,
        options: TypeOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Type text into an optional target or currently focused element."""
        return await self.execute("page.type", session_id=session_id, params=options.to_dict())

    async def page_press(
        self,
        options: PressOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Press a keyboard key or shortcut."""
        return await self.execute("page.press", session_id=session_id, params=options.to_dict())

    async def page_select(
        self,
        options: SelectOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Select option(s) inside a <select> element."""
        return await self.execute("page.select", session_id=session_id, params=options.to_dict())

    async def page_check(
        self,
        options: CheckOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Idempotently check a checkbox or radio input."""
        return await self.execute("page.check", session_id=session_id, params=options.to_dict())

    async def page_uncheck(
        self,
        options: CheckOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Idempotently uncheck a checkbox input."""
        params = options.to_dict()
        params["checked"] = False
        return await self.execute("page.uncheck", session_id=session_id, params=params)

    async def page_back(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Navigate back in history on the active tab."""
        return await self.execute("page.back", session_id=session_id)

    async def page_forward(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Navigate forward in history on the active tab."""
        return await self.execute("page.forward", session_id=session_id)

    async def page_reload(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Reload the active page."""
        return await self.execute("page.reload", session_id=session_id)

    async def page_wait(
        self,
        options: WaitOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Wait for a duration, selector state, text, URL, or load state."""
        return await self.execute("page.wait", session_id=session_id, params=options.to_dict())

    async def page_screenshot(
        self,
        options: ScreenshotOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Capture a viewport, full-page, or element screenshot."""
        params = options.to_dict() if options is not None else {}
        return await self.execute("page.screenshot", session_id=session_id, params=params)

    async def page_upload(
        self,
        options: UploadOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Attach one or more local files to a file input element."""
        return await self.execute("page.upload", session_id=session_id, params=options.to_dict())

    async def page_drag(
        self,
        options: DragOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Drag smoothly from a source target to a destination target."""
        return await self.execute("page.drag", session_id=session_id, params=options.to_dict())

    async def page_dialog(
        self,
        options: DialogOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Inspect, accept, dismiss, or arm handling for JavaScript dialogs."""
        params = options.to_dict() if options is not None else {}
        return await self.execute("page.dialog", session_id=session_id, params=params)

    async def page_eval(
        self,
        options: EvalOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Evaluate a JavaScript expression or function on the page or element."""
        return await self.execute("page.eval", session_id=session_id, params=options.to_dict())
