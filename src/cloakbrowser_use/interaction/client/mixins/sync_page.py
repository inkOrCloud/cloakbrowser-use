# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Sync page action methods for AgentClient."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    import asyncio

    from cloakbrowser_use.interaction.client.async_client import AsyncAgentClient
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


class PageMixin:
    """Page navigation, inspection, and interaction actions."""

    if TYPE_CHECKING:
        _loop: asyncio.AbstractEventLoop
        _async_client: AsyncAgentClient

    def goto(
        self,
        url: str,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Navigate the session's active page to a URL."""
        return self._loop.run_until_complete(self._async_client.goto(url, session_id=session_id))

    def page_info(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Return the active page's URL and title."""
        return self._loop.run_until_complete(self._async_client.page_info(session_id=session_id))

    def page_state(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Return active page runtime state, viewport, scroll, frames, and focus."""
        return self._loop.run_until_complete(self._async_client.page_state(session_id=session_id))

    def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Capture DOM tree, HTML, or cleaned text from the active page."""
        return self._loop.run_until_complete(
            self._async_client.page_dom(options, session_id=session_id)
        )

    def page_axtree(
        self,
        options: AxTreeOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Capture and compact the accessibility tree of the active page."""
        return self._loop.run_until_complete(
            self._async_client.page_axtree(options, session_id=session_id)
        )

    def page_click(
        self,
        options: ClickOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Click an element ref, CSS selector, or viewport coordinates."""
        return self._loop.run_until_complete(
            self._async_client.page_click(options, session_id=session_id)
        )

    def page_hover(
        self,
        options: HoverOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Hover over an element ref, CSS selector, or viewport coordinates."""
        return self._loop.run_until_complete(
            self._async_client.page_hover(options, session_id=session_id)
        )

    def page_scroll(
        self,
        options: ScrollOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Scroll the active page, container, or element into view."""
        return self._loop.run_until_complete(
            self._async_client.page_scroll(options, session_id=session_id)
        )

    def page_fill(
        self,
        options: FillOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Focus and fill an input element by ref or CSS selector."""
        return self._loop.run_until_complete(
            self._async_client.page_fill(options, session_id=session_id)
        )

    def page_type(
        self,
        options: TypeOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Type text into an optional target or currently focused element."""
        return self._loop.run_until_complete(
            self._async_client.page_type(options, session_id=session_id)
        )

    def page_press(
        self,
        options: PressOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Press a keyboard key or shortcut."""
        return self._loop.run_until_complete(
            self._async_client.page_press(options, session_id=session_id)
        )

    def page_select(
        self,
        options: SelectOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Select option(s) inside a <select> element."""
        return self._loop.run_until_complete(
            self._async_client.page_select(options, session_id=session_id)
        )

    def page_check(
        self,
        options: CheckOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Idempotently check a checkbox or radio input."""
        return self._loop.run_until_complete(
            self._async_client.page_check(options, session_id=session_id)
        )

    def page_uncheck(
        self,
        options: CheckOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Idempotently uncheck a checkbox input."""
        return self._loop.run_until_complete(
            self._async_client.page_uncheck(options, session_id=session_id)
        )

    def page_back(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Navigate back in history on the active tab."""
        return self._loop.run_until_complete(self._async_client.page_back(session_id=session_id))

    def page_forward(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Navigate forward in history on the active tab."""
        return self._loop.run_until_complete(self._async_client.page_forward(session_id=session_id))

    def page_reload(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Reload the active page."""
        return self._loop.run_until_complete(self._async_client.page_reload(session_id=session_id))

    def page_wait(
        self,
        options: WaitOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Wait for a duration, selector state, text, URL, or load state."""
        return self._loop.run_until_complete(
            self._async_client.page_wait(options, session_id=session_id)
        )

    def page_screenshot(
        self,
        options: ScreenshotOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Capture a viewport, full-page, or element screenshot."""
        return self._loop.run_until_complete(
            self._async_client.page_screenshot(options, session_id=session_id)
        )

    def page_upload(
        self,
        options: UploadOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Attach one or more local files to a file input element."""
        return self._loop.run_until_complete(
            self._async_client.page_upload(options, session_id=session_id)
        )

    def page_drag(
        self,
        options: DragOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Drag smoothly from a source target to a destination target."""
        return self._loop.run_until_complete(
            self._async_client.page_drag(options, session_id=session_id)
        )

    def page_dialog(
        self,
        options: DialogOptions | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Inspect, accept, dismiss, or arm handling for JavaScript dialogs."""
        return self._loop.run_until_complete(
            self._async_client.page_dialog(options, session_id=session_id)
        )

    def page_eval(
        self,
        options: EvalOptions,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Evaluate a JavaScript expression or function on the page or element."""
        return self._loop.run_until_complete(
            self._async_client.page_eval(options, session_id=session_id)
        )
