# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Asynchronous agent client."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.client.async_session import AsyncSessionProxy
from cloakbrowser_use.interaction.client.mixins.async_page import AsyncPageMixin
from cloakbrowser_use.interaction.client.mixins.async_tab import AsyncTabMixin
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
    from cloakbrowser_use.protocol.session import SessionConfig
    from cloakbrowser_use.protocol.session_info import SessionInfoOptions
    from cloakbrowser_use.service.runtime import BrowserService


class AsyncAgentClient(AsyncPageMixin, AsyncTabMixin):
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

    async def session_info(
        self,
        session_id: str = DEFAULT_SESSION_ID,
        options: SessionInfoOptions | None = None,
    ) -> ActionResponse:
        """Inspect runtime status, configuration, and tabs of a specific session."""
        params = options.to_params() if options is not None else None
        return await self.execute("session.info", session_id=session_id, params=params)

    async def close_session(self, session_id: str = DEFAULT_SESSION_ID) -> ActionResponse:
        """Close a specific session."""
        return await self.execute("session.close", session_id=session_id)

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
