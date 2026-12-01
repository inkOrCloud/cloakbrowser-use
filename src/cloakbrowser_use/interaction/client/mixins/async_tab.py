# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Async raw CDP and tab methods for AsyncAgentClient."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.messages import ActionResponse


class AsyncTabMixin:
    """Raw CDP and tab management actions."""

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
