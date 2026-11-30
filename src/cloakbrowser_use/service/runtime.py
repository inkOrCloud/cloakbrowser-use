# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core service runtime coordinating action routing and session-scoped CDP execution."""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import CloakBrowserUseError, ErrorCode
from cloakbrowser_use.protocol.messages import ActionResponse, ErrorDetail
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID
from cloakbrowser_use.service.core_actions import register_core_actions
from cloakbrowser_use.service.driver import CloakBrowserDriver
from cloakbrowser_use.service.router import ActionContext, ActionRouter
from cloakbrowser_use.service.session_manager import SessionManager

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.messages import ActionRequest
    from cloakbrowser_use.protocol.session import SessionConfig
    from cloakbrowser_use.service.driver import BrowserDriverProtocol
    from cloakbrowser_use.service.router import ActionSpec

MS_PER_SECOND = 1000.0
EXECUTION_ERRORS = (OSError, RuntimeError, TimeoutError, TypeError, ValueError, KeyError)


class BrowserService:
    """Service-layer facade executing ActionRequests over persistent CDP sessions."""

    def __init__(
        self,
        driver: BrowserDriverProtocol | None = None,
        *,
        default_config: SessionConfig | None = None,
        version: str = "0.1.0",
    ) -> None:
        """Initialize the service runtime with a driver, session manager, and router."""
        self._driver: BrowserDriverProtocol = driver or CloakBrowserDriver()
        self._session_manager = SessionManager(
            self._driver,
            default_config=default_config,
        )
        self._router = ActionRouter()
        self._version = version
        register_core_actions(self._router)

    @property
    def version(self) -> str:
        """Return the service version string."""
        return self._version

    @property
    def router(self) -> ActionRouter:
        """Return the registered action router."""
        return self._router

    @property
    def session_manager(self) -> SessionManager:
        """Return the session manager."""
        return self._session_manager

    async def handle_request(self, request: ActionRequest) -> ActionResponse:
        """Execute a single ActionRequest and return a structured ActionResponse."""
        started = time.perf_counter()
        meta: dict[str, object] = {}
        try:
            spec = self._router.resolve(request.action)
            data, meta = await self._dispatch_spec(spec, request)
        except CloakBrowserUseError as exc:
            meta["duration_ms"] = round((time.perf_counter() - started) * MS_PER_SECOND, 2)
            error = ErrorDetail(code=exc.code, message=exc.message, details=exc.details)
            return ActionResponse.failure(request, error, meta=meta)
        except EXECUTION_ERRORS as exc:
            meta["duration_ms"] = round((time.perf_counter() - started) * MS_PER_SECOND, 2)
            error = ErrorDetail(
                code=ErrorCode.EXECUTION_ERROR,
                message=str(exc) or type(exc).__name__,
                details={"exception_type": type(exc).__name__},
            )
            return ActionResponse.failure(request, error, meta=meta)

        meta["duration_ms"] = round((time.perf_counter() - started) * MS_PER_SECOND, 2)
        return ActionResponse.success(request, data=data, meta=meta)

    async def _dispatch_spec(
        self,
        spec: ActionSpec,
        request: ActionRequest,
    ) -> tuple[dict[str, object], dict[str, object]]:
        timeout_sec = request.timeout_ms / MS_PER_SECOND
        if not spec.requires_session:
            ctx = ActionContext(
                service=self,
                session_manager=self._session_manager,
                request=request,
            )
            data = await asyncio.wait_for(spec.handler(ctx), timeout=timeout_sec)
            return data, {}

        session_id = request.session_id or DEFAULT_SESSION_ID
        if spec.auto_create_session:
            record = await self._session_manager.get_or_create_session(session_id)
        else:
            record = await self._session_manager.get_session(session_id)

        meta: dict[str, object] = {
            "browser_id": record.connection.browser_id,
            "connection_id": record.connection.connection_id,
        }
        async with record.lock:
            ctx = ActionContext(
                service=self,
                session_manager=self._session_manager,
                request=request,
                session=record,
            )
            data = await asyncio.wait_for(spec.handler(ctx), timeout=timeout_sec)
            record.touch()
            meta["operation_count"] = record.operation_count
            if record.connection.active_tab_id is not None:
                meta["tab_id"] = record.connection.active_tab_id
        return data, meta

    async def shutdown(self) -> None:
        """Close all managed browser sessions and release runtime resources."""
        await self._session_manager.close_all()
