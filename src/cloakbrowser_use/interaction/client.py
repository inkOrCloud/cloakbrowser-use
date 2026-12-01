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
