# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Transport abstractions connecting the interaction layer to the service layer."""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import TYPE_CHECKING, Protocol

from cloakbrowser_use.protocol.errors import (
    CloakBrowserUseError,
    DaemonUnavailableError,
    TransportError,
)
from cloakbrowser_use.protocol.messages import ActionResponse
from cloakbrowser_use.service.daemon import (
    DEFAULT_STARTUP_TIMEOUT_MS,
    MAX_LINE_BYTES,
    MS_PER_SECOND,
    default_socket_path,
    probe_daemon,
    spawn_daemon_process,
)
from cloakbrowser_use.service.runtime import BrowserService

if TYPE_CHECKING:
    from pathlib import Path

    from cloakbrowser_use.protocol.messages import ActionRequest, DaemonStatus

TRANSPORT_GRACE_SECONDS = 2.0


class ServiceTransport(Protocol):
    """Transport protocol sending ActionRequests to a service runtime."""

    async def send(self, request: ActionRequest) -> ActionResponse:
        """Send an ActionRequest and await its ActionResponse."""

    async def close(self) -> None:
        """Release any resources held by the transport."""


class InProcessTransport:
    """Transport executing ActionRequests directly against an in-process BrowserService."""

    def __init__(
        self,
        service: BrowserService | None = None,
        *,
        owns_service: bool = True,
    ) -> None:
        """Initialize the transport with a local BrowserService instance."""
        self._service = service if service is not None else BrowserService()
        self._owns_service = owns_service

    async def send(self, request: ActionRequest) -> ActionResponse:
        """Dispatch the request directly to the in-process BrowserService."""
        return await self._service.handle_request(request)

    async def close(self) -> None:
        """Shut down the owned BrowserService if configured."""
        if self._owns_service:
            await self._service.shutdown()


class UnixSocketTransport:
    """Transport communicating with the local daemon over a Unix Domain Socket."""

    def __init__(
        self,
        socket_path: Path | None = None,
        *,
        auto_start: bool = True,
        startup_timeout_ms: int = DEFAULT_STARTUP_TIMEOUT_MS,
    ) -> None:
        """Configure a Unix Domain Socket transport targeting the service daemon."""
        self.socket_path = socket_path or default_socket_path()
        self.auto_start = auto_start
        self.startup_timeout_ms = startup_timeout_ms

    async def daemon_status(self) -> DaemonStatus:
        """Probe the target daemon socket without auto-starting it."""
        return await probe_daemon(self.socket_path)

    async def _open_connection(
        self,
    ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        try:
            return await asyncio.open_unix_connection(
                str(self.socket_path),
                limit=MAX_LINE_BYTES,
            )
        except OSError as initial_exc:
            if not self.auto_start:
                raise DaemonUnavailableError(
                    str(self.socket_path), str(initial_exc)
                ) from initial_exc
            await spawn_daemon_process(
                self.socket_path,
                startup_timeout_ms=self.startup_timeout_ms,
            )
            try:
                return await asyncio.open_unix_connection(
                    str(self.socket_path),
                    limit=MAX_LINE_BYTES,
                )
            except OSError as retry_exc:
                raise DaemonUnavailableError(str(self.socket_path), str(retry_exc)) from retry_exc

    async def send(self, request: ActionRequest) -> ActionResponse:
        """Send an ActionRequest over NDJSON and parse the ActionResponse."""
        reader, writer = await self._open_connection()
        timeout_sec = (request.timeout_ms / MS_PER_SECOND) + TRANSPORT_GRACE_SECONDS
        try:
            writer.write(request.to_json_line().encode("utf-8"))
            await writer.drain()
            raw_line = await asyncio.wait_for(reader.readline(), timeout=timeout_sec)
            if not raw_line:
                msg = "Daemon closed the connection before returning a response."
                raise TransportError(msg, details={"socket_path": str(self.socket_path)})
            return ActionResponse.from_json_line(raw_line.decode("utf-8"))
        except (OSError, TimeoutError, json.JSONDecodeError, CloakBrowserUseError) as exc:
            if isinstance(exc, CloakBrowserUseError):
                raise
            msg = f"Unix socket transport failed: {exc}"
            raise TransportError(msg, details={"socket_path": str(self.socket_path)}) from exc
        finally:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()

    async def close(self) -> None:
        """No-op close for stateless per-request Unix socket connections."""
