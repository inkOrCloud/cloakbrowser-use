# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Async session proxy for the agent SDK."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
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
    from cloakbrowser_use.protocol.session import SessionConfig
    from cloakbrowser_use.protocol.session_info import SessionInfoOptions


class AsyncSessionProxy:
    """Async convenience handle bound to a single persistent session ID."""

    def __init__(self, client: AsyncAgentClient, session_id: str) -> None:
        """Bind the proxy to an AsyncAgentClient and session ID."""
        self.client = client
        self.session_id = session_id

    async def create(self, config: SessionConfig | None = None) -> ActionResponse:
        """Create this session explicitly on the service layer."""
        return await self.client.create_session(self.session_id, config=config)

    async def info(self, options: SessionInfoOptions | None = None) -> ActionResponse:
        """Inspect this session's runtime status, configuration, and tabs."""
        return await self.client.session_info(self.session_id, options)

    async def goto(self, url: str) -> ActionResponse:
        """Navigate this session's active page to a URL."""
        return await self.client.goto(url, session_id=self.session_id)

    async def page_info(self) -> ActionResponse:
        """Fetch the active page URL and title for this session."""
        return await self.client.page_info(session_id=self.session_id)

    async def page_state(self) -> ActionResponse:
        """Fetch runtime state, viewport, scroll, frames, and focus info for this session."""
        return await self.client.page_state(session_id=self.session_id)

    async def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
    ) -> ActionResponse:
        """Fetch a DOM tree, HTML, or cleaned text snapshot for this session's active page."""
        return await self.client.page_dom(options, session_id=self.session_id)

    async def page_axtree(
        self,
        options: AxTreeOptions | None = None,
    ) -> ActionResponse:
        """Fetch the accessibility tree snapshot for this session's active page."""
        return await self.client.page_axtree(options, session_id=self.session_id)

    async def page_click(self, options: ClickOptions) -> ActionResponse:
        """Click an element ref, CSS selector, or viewport coordinates."""
        return await self.client.page_click(options, session_id=self.session_id)

    async def page_hover(self, options: HoverOptions) -> ActionResponse:
        """Hover over an element ref, CSS selector, or viewport coordinates."""
        return await self.client.page_hover(options, session_id=self.session_id)

    async def page_scroll(self, options: ScrollOptions | None = None) -> ActionResponse:
        """Scroll the active page, container, or element into view."""
        return await self.client.page_scroll(options, session_id=self.session_id)

    async def page_fill(self, options: FillOptions) -> ActionResponse:
        """Focus and fill an input element by ref or CSS selector."""
        return await self.client.page_fill(options, session_id=self.session_id)

    async def page_type(self, options: TypeOptions) -> ActionResponse:
        """Type text into an optional target or currently focused element."""
        return await self.client.page_type(options, session_id=self.session_id)

    async def page_press(self, options: PressOptions) -> ActionResponse:
        """Press a keyboard key or shortcut."""
        return await self.client.page_press(options, session_id=self.session_id)

    async def page_select(self, options: SelectOptions) -> ActionResponse:
        """Select option(s) inside a <select> element."""
        return await self.client.page_select(options, session_id=self.session_id)

    async def page_check(self, options: CheckOptions) -> ActionResponse:
        """Idempotently check a checkbox or radio input."""
        return await self.client.page_check(options, session_id=self.session_id)

    async def page_uncheck(self, options: CheckOptions) -> ActionResponse:
        """Idempotently uncheck a checkbox input."""
        return await self.client.page_uncheck(options, session_id=self.session_id)

    async def page_back(self) -> ActionResponse:
        """Navigate back in history on this session's active tab."""
        return await self.client.page_back(session_id=self.session_id)

    async def page_forward(self) -> ActionResponse:
        """Navigate forward in history on this session's active tab."""
        return await self.client.page_forward(session_id=self.session_id)

    async def page_reload(self) -> ActionResponse:
        """Reload this session's active page."""
        return await self.client.page_reload(session_id=self.session_id)

    async def page_wait(self, options: WaitOptions) -> ActionResponse:
        """Wait for a duration, selector state, text, URL, or load state."""
        return await self.client.page_wait(options, session_id=self.session_id)

    async def page_screenshot(self, options: ScreenshotOptions | None = None) -> ActionResponse:
        """Capture a viewport, full-page, or element screenshot."""
        return await self.client.page_screenshot(options, session_id=self.session_id)

    async def page_upload(self, options: UploadOptions) -> ActionResponse:
        """Attach one or more local files to a file input element."""
        return await self.client.page_upload(options, session_id=self.session_id)

    async def page_drag(self, options: DragOptions) -> ActionResponse:
        """Drag smoothly from a source target to a destination target."""
        return await self.client.page_drag(options, session_id=self.session_id)

    async def page_dialog(self, options: DialogOptions | None = None) -> ActionResponse:
        """Inspect, accept, dismiss, or arm handling for JavaScript dialogs."""
        return await self.client.page_dialog(options, session_id=self.session_id)

    async def page_eval(self, options: EvalOptions) -> ActionResponse:
        """Evaluate a JavaScript expression or function on the active page or element."""
        return await self.client.page_eval(options, session_id=self.session_id)

    async def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> ActionResponse:
        """Send a raw CDP command over this session's persistent connection."""
        return await self.client.send_cdp(method, params, session_id=self.session_id)

    async def list_tabs(self) -> ActionResponse:
        """List all live tabs in this session."""
        return await self.client.list_tabs(session_id=self.session_id)

    async def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
    ) -> ActionResponse:
        """Open a new tab in this session."""
        return await self.client.create_tab(url, activate=activate, session_id=self.session_id)

    async def switch_tab(self, tab_id: str) -> ActionResponse:
        """Switch the active tab in this session."""
        return await self.client.switch_tab(tab_id, session_id=self.session_id)

    async def close_tab(self, tab_id: str | None = None) -> ActionResponse:
        """Close a tab in this session."""
        return await self.client.close_tab(tab_id, session_id=self.session_id)

    async def close(self) -> ActionResponse:
        """Close this session and release its underlying CDP connection."""
        return await self.client.close_session(self.session_id)
