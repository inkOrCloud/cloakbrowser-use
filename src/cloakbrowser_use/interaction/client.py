# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Sync and async Python SDK clients for agent interaction."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.transport import (
    InProcessTransport,
    UnixSocketTransport,
)
from cloakbrowser_use.protocol.messages import DEFAULT_TIMEOUT_MS, ActionRequest
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID
from cloakbrowser_use.service.daemon import DEFAULT_STARTUP_TIMEOUT_MS

if TYPE_CHECKING:
    from pathlib import Path
    from types import TracebackType

    from typing_extensions import Self

    from cloakbrowser_use.interaction.transport import ServiceTransport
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
    from cloakbrowser_use.service.runtime import BrowserService


class AsyncSessionProxy:
    """Async convenience handle bound to a single persistent session ID."""

    def __init__(self, client: AsyncAgentClient, session_id: str) -> None:
        """Bind the proxy to an AsyncAgentClient and session ID."""
        self.client = client
        self.session_id = session_id

    async def create(self, config: SessionConfig | None = None) -> ActionResponse:
        """Create this session explicitly on the service layer."""
        return await self.client.create_session(self.session_id, config=config)

    async def info(self) -> ActionResponse:
        """Inspect this session's metadata and active connection ID."""
        return await self.client.session_info(self.session_id)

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


class AsyncAgentClient:
    """Asynchronous interaction-layer client communicating with BrowserService."""

    def __init__(self, transport: ServiceTransport) -> None:
        """Initialize the client with a ServiceTransport."""
        self._transport = transport

    @classmethod
    def in_process(
        cls,
        service: BrowserService | None = None,
        *,
        owns_service: bool = True,
    ) -> AsyncAgentClient:
        """Create a client running directly against an in-process BrowserService."""
        return cls(InProcessTransport(service=service, owns_service=owns_service))

    @classmethod
    def connect(
        cls,
        socket_path: Path | None = None,
        *,
        auto_start: bool = True,
        startup_timeout_ms: int = DEFAULT_STARTUP_TIMEOUT_MS,
    ) -> AsyncAgentClient:
        """Create a client connected to the local Unix socket service daemon."""
        return cls(
            UnixSocketTransport(
                socket_path=socket_path,
                auto_start=auto_start,
                startup_timeout_ms=startup_timeout_ms,
            )
        )

    async def execute(
        self,
        action: str,
        *,
        session_id: str | None = DEFAULT_SESSION_ID,
        params: dict[str, object] | None = None,
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
    ) -> ActionResponse:
        """Send an ActionRequest and return its ActionResponse envelope."""
        request = ActionRequest(
            action=action,
            session_id=session_id,
            params=params if params is not None else {},
            timeout_ms=timeout_ms,
        )
        return await self._transport.send(request)

    async def ping(self) -> ActionResponse:
        """Check service liveness."""
        return await self.execute("system.ping", session_id=None)

    async def info(self) -> ActionResponse:
        """Retrieve service runtime environment and registered action metadata."""
        return await self.execute("system.info", session_id=None)

    async def create_session(
        self,
        session_id: str = DEFAULT_SESSION_ID,
        config: SessionConfig | None = None,
    ) -> ActionResponse:
        """Create a persistent browser session."""
        params: dict[str, object] = {}
        if config is not None:
            params["config"] = config.to_dict()
        return await self.execute("session.create", session_id=session_id, params=params)

    async def list_sessions(self) -> ActionResponse:
        """List all active sessions on the service."""
        return await self.execute("session.list", session_id=None)

    async def session_info(self, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Inspect a specific session."""
        return await self.execute("session.info", session_id=session_id)

    async def close_session(self, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Close a specific session."""
        return await self.execute("session.close", session_id=session_id)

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

    async def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Execute a raw CDP command on the session's persistent CDP connection."""
        payload: dict[str, object] = {"method": method}
        if params is not None:
            payload["params"] = params
        return await self.execute("cdp.send", session_id=session_id, params=payload)

    async def list_tabs(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """List all live tabs in the session."""
        return await self.execute("tab.list", session_id=session_id)

    async def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Open a new tab in the session."""
        payload: dict[str, object] = {"activate": activate}
        if url is not None:
            payload["url"] = url
        return await self.execute("tab.create", session_id=session_id, params=payload)

    async def switch_tab(
        self,
        tab_id: str,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Switch the active tab in the session."""
        return await self.execute("tab.switch", session_id=session_id, params={"tab_id": tab_id})

    async def close_tab(
        self,
        tab_id: str | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Close a tab in the session."""
        payload: dict[str, object] = {}
        if tab_id is not None:
            payload["tab_id"] = tab_id
        return await self.execute("tab.close", session_id=session_id, params=payload)

    def session(self, session_id: str = DEFAULT_SESSION_ID) -> AsyncSessionProxy:
        """Return an AsyncSessionProxy bound to session_id."""
        return AsyncSessionProxy(self, session_id)

    async def close(self) -> None:
        """Close the underlying transport."""
        await self._transport.close()

    async def __aenter__(self) -> Self:
        """Enter the async context manager."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit the async context manager and close the transport."""
        await self.close()


class SessionProxy:
    """Synchronous convenience handle bound to a single persistent session ID."""

    def __init__(self, client: AgentClient, session_id: str) -> None:
        """Bind the proxy to an AgentClient and session ID."""
        self.client = client
        self.session_id = session_id

    def create(self, config: SessionConfig | None = None) -> ActionResponse:
        """Create this session explicitly on the service layer."""
        return self.client.create_session(self.session_id, config=config)

    def info(self) -> ActionResponse:
        """Inspect this session's metadata and active connection ID."""
        return self.client.session_info(self.session_id)

    def goto(self, url: str) -> ActionResponse:
        """Navigate this session's active page to a URL."""
        return self.client.goto(url, session_id=self.session_id)

    def page_info(self) -> ActionResponse:
        """Fetch the active page URL and title for this session."""
        return self.client.page_info(session_id=self.session_id)

    def page_state(self) -> ActionResponse:
        """Fetch runtime state, viewport, scroll, frames, and focus info for this session."""
        return self.client.page_state(session_id=self.session_id)

    def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
    ) -> ActionResponse:
        """Fetch a DOM tree, HTML, or cleaned text snapshot for this session's active page."""
        return self.client.page_dom(options, session_id=self.session_id)

    def page_axtree(
        self,
        options: AxTreeOptions | None = None,
    ) -> ActionResponse:
        """Fetch the accessibility tree snapshot for this session's active page."""
        return self.client.page_axtree(options, session_id=self.session_id)

    def page_click(self, options: ClickOptions) -> ActionResponse:
        """Click an element ref, CSS selector, or viewport coordinates."""
        return self.client.page_click(options, session_id=self.session_id)

    def page_hover(self, options: HoverOptions) -> ActionResponse:
        """Hover over an element ref, CSS selector, or viewport coordinates."""
        return self.client.page_hover(options, session_id=self.session_id)

    def page_scroll(self, options: ScrollOptions | None = None) -> ActionResponse:
        """Scroll the active page, container, or element into view."""
        return self.client.page_scroll(options, session_id=self.session_id)

    def page_fill(self, options: FillOptions) -> ActionResponse:
        """Focus and fill an input element by ref or CSS selector."""
        return self.client.page_fill(options, session_id=self.session_id)

    def page_type(self, options: TypeOptions) -> ActionResponse:
        """Type text into an optional target or currently focused element."""
        return self.client.page_type(options, session_id=self.session_id)

    def page_press(self, options: PressOptions) -> ActionResponse:
        """Press a keyboard key or shortcut."""
        return self.client.page_press(options, session_id=self.session_id)

    def page_select(self, options: SelectOptions) -> ActionResponse:
        """Select option(s) inside a <select> element."""
        return self.client.page_select(options, session_id=self.session_id)

    def page_check(self, options: CheckOptions) -> ActionResponse:
        """Idempotently check a checkbox or radio input."""
        return self.client.page_check(options, session_id=self.session_id)

    def page_uncheck(self, options: CheckOptions) -> ActionResponse:
        """Idempotently uncheck a checkbox input."""
        return self.client.page_uncheck(options, session_id=self.session_id)

    def page_back(self) -> ActionResponse:
        """Navigate back in history on this session's active tab."""
        return self.client.page_back(session_id=self.session_id)

    def page_forward(self) -> ActionResponse:
        """Navigate forward in history on this session's active tab."""
        return self.client.page_forward(session_id=self.session_id)

    def page_reload(self) -> ActionResponse:
        """Reload this session's active page."""
        return self.client.page_reload(session_id=self.session_id)

    def page_wait(self, options: WaitOptions) -> ActionResponse:
        """Wait for a duration, selector state, text, URL, or load state."""
        return self.client.page_wait(options, session_id=self.session_id)

    def page_screenshot(self, options: ScreenshotOptions | None = None) -> ActionResponse:
        """Capture a viewport, full-page, or element screenshot."""
        return self.client.page_screenshot(options, session_id=self.session_id)

    def page_upload(self, options: UploadOptions) -> ActionResponse:
        """Attach one or more local files to a file input element."""
        return self.client.page_upload(options, session_id=self.session_id)

    def page_drag(self, options: DragOptions) -> ActionResponse:
        """Drag smoothly from a source target to a destination target."""
        return self.client.page_drag(options, session_id=self.session_id)

    def page_dialog(self, options: DialogOptions | None = None) -> ActionResponse:
        """Inspect, accept, dismiss, or arm handling for JavaScript dialogs."""
        return self.client.page_dialog(options, session_id=self.session_id)

    def page_eval(self, options: EvalOptions) -> ActionResponse:
        """Evaluate a JavaScript expression or function on the active page or element."""
        return self.client.page_eval(options, session_id=self.session_id)

    def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> ActionResponse:
        """Send a raw CDP command over this session's persistent connection."""
        return self.client.send_cdp(method, params, session_id=self.session_id)

    def list_tabs(self) -> ActionResponse:
        """List all live tabs in this session."""
        return self.client.list_tabs(session_id=self.session_id)

    def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
    ) -> ActionResponse:
        """Open a new tab in this session."""
        return self.client.create_tab(url, activate=activate, session_id=self.session_id)

    def switch_tab(self, tab_id: str) -> ActionResponse:
        """Switch the active tab in this session."""
        return self.client.switch_tab(tab_id, session_id=self.session_id)

    def close_tab(self, tab_id: str | None = None) -> ActionResponse:
        """Close a tab in this session."""
        return self.client.close_tab(tab_id, session_id=self.session_id)

    def close(self) -> ActionResponse:
        """Close this session and release its underlying CDP connection."""
        return self.client.close_session(self.session_id)


class AgentClient:
    """Synchronous interaction-layer client wrapping AsyncAgentClient."""

    def __init__(self, transport: ServiceTransport) -> None:
        """Initialize a synchronous client backed by an internal event loop."""
        self._loop = asyncio.new_event_loop()
        self._async_client = AsyncAgentClient(transport)
        self._closed = False

    @classmethod
    def in_process(
        cls,
        service: BrowserService | None = None,
        *,
        owns_service: bool = True,
    ) -> AgentClient:
        """Create a sync client running directly against an in-process BrowserService."""
        return cls(InProcessTransport(service=service, owns_service=owns_service))

    @classmethod
    def connect(
        cls,
        socket_path: Path | None = None,
        *,
        auto_start: bool = True,
        startup_timeout_ms: int = DEFAULT_STARTUP_TIMEOUT_MS,
    ) -> AgentClient:
        """Create a sync client connected to the local Unix socket service daemon."""
        return cls(
            UnixSocketTransport(
                socket_path=socket_path,
                auto_start=auto_start,
                startup_timeout_ms=startup_timeout_ms,
            )
        )

    def execute(
        self,
        action: str,
        *,
        session_id: str | None = DEFAULT_SESSION_ID,
        params: dict[str, object] | None = None,
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
    ) -> ActionResponse:
        """Execute an action synchronously and return its ActionResponse."""
        return self._loop.run_until_complete(
            self._async_client.execute(
                action,
                session_id=session_id,
                params=params,
                timeout_ms=timeout_ms,
            )
        )

    def ping(self) -> ActionResponse:
        """Check service liveness."""
        return self._loop.run_until_complete(self._async_client.ping())

    def info(self) -> ActionResponse:
        """Retrieve service runtime environment and registered action metadata."""
        return self._loop.run_until_complete(self._async_client.info())

    def create_session(
        self,
        session_id: str = DEFAULT_SESSION_ID,
        config: SessionConfig | None = None,
    ) -> ActionResponse:
        """Create a persistent browser session."""
        return self._loop.run_until_complete(
            self._async_client.create_session(session_id, config=config)
        )

    def list_sessions(self) -> ActionResponse:
        """List all active sessions on the service."""
        return self._loop.run_until_complete(self._async_client.list_sessions())

    def session_info(self, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Inspect a specific session."""
        return self._loop.run_until_complete(self._async_client.session_info(session_id))

    def close_session(self, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Close a specific session."""
        return self._loop.run_until_complete(self._async_client.close_session(session_id))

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

    def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Execute a raw CDP command on the session's persistent CDP connection."""
        return self._loop.run_until_complete(
            self._async_client.send_cdp(method, params, session_id=session_id)
        )

    def list_tabs(self, *, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """List all live tabs in the session."""
        return self._loop.run_until_complete(self._async_client.list_tabs(session_id=session_id))

    def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Open a new tab in the session."""
        return self._loop.run_until_complete(
            self._async_client.create_tab(url, activate=activate, session_id=session_id)
        )

    def switch_tab(
        self,
        tab_id: str,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Switch the active tab in the session."""
        return self._loop.run_until_complete(
            self._async_client.switch_tab(tab_id, session_id=session_id)
        )

    def close_tab(
        self,
        tab_id: str | None = None,
        *,
        session_id: str = DEFAULT_SESSION_ID,
    ) -> ActionResponse:
        """Close a tab in the session."""
        return self._loop.run_until_complete(
            self._async_client.close_tab(tab_id, session_id=session_id)
        )

    def session(self, session_id: str = DEFAULT_SESSION_ID) -> SessionProxy:
        """Return a SessionProxy bound to session_id."""
        return SessionProxy(self, session_id)

    def close(self) -> None:
        """Close the transport and internal event loop."""
        if self._closed:
            return
        self._closed = True
        try:
            self._loop.run_until_complete(self._async_client.close())
        finally:
            self._loop.close()

    def __enter__(self) -> Self:
        """Enter the context manager."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit the context manager and release resources."""
        self.close()
