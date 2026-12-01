# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Synchronous agent client."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.client.async_client import AsyncAgentClient
from cloakbrowser_use.interaction.client.mixins.sync_page import PageMixin
from cloakbrowser_use.interaction.client.mixins.sync_tab import TabMixin
from cloakbrowser_use.interaction.client.session import SessionProxy
from cloakbrowser_use.interaction.transport import (
    InProcessTransport,
    UnixSocketTransport,
)
from cloakbrowser_use.protocol.messages import DEFAULT_TIMEOUT_MS
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID
from cloakbrowser_use.service.daemon import DEFAULT_STARTUP_TIMEOUT_MS

if TYPE_CHECKING:
    from pathlib import Path
    from types import TracebackType

    from typing_extensions import Self

    from cloakbrowser_use.interaction.transport import ServiceTransport
    from cloakbrowser_use.protocol.messages import ActionResponse
    from cloakbrowser_use.protocol.session import SessionConfig
    from cloakbrowser_use.protocol.session_info import SessionInfoOptions
    from cloakbrowser_use.service.runtime import BrowserService


class AgentClient(PageMixin, TabMixin):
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

    def session_info(
        self,
        session_id: str = DEFAULT_SESSION_ID,
        options: SessionInfoOptions | None = None,
    ) -> ActionResponse:
        """Inspect runtime status, configuration, and tabs of a specific session."""
        return self._loop.run_until_complete(self._async_client.session_info(session_id, options))

    def close_session(self, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Close a specific session."""
        return self._loop.run_until_complete(self._async_client.close_session(session_id))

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
