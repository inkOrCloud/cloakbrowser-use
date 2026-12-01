# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Sync raw CDP and tab methods for AgentClient."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    import asyncio

    from cloakbrowser_use.interaction.client.async_client import AsyncAgentClient
    from cloakbrowser_use.protocol.messages import ActionResponse


class TabMixin:
    """Raw CDP and tab management actions."""

    if TYPE_CHECKING:
        _loop: asyncio.AbstractEventLoop
        _async_client: AsyncAgentClient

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
