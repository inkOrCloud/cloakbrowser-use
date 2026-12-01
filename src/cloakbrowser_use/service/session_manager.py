# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Session lifecycle management binding each session to one persistent CDP connection."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import SessionAlreadyExistsError, SessionNotFoundError
from cloakbrowser_use.protocol.session import SessionConfig, SessionSummary
from cloakbrowser_use.protocol.session_info import (
    SessionInfo,
    SessionInfoOptions,
    SessionState,
    redact_proxy,
)

if TYPE_CHECKING:
    from cloakbrowser_use.service.driver import BrowserConnectionProtocol, BrowserDriverProtocol


MS_PER_SECOND = 1000


def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def _elapsed_ms(since: str) -> int:
    started = datetime.fromisoformat(since)
    elapsed = datetime.now(tz=timezone.utc) - started
    return max(0, int(elapsed.total_seconds() * MS_PER_SECOND))


@dataclass
class SessionRecord:
    """Runtime record associating a session ID with a single CDP connection."""

    session_id: str
    config: SessionConfig
    connection: BrowserConnectionProtocol
    created_at: str = field(default_factory=_utc_now)
    last_used_at: str = field(default_factory=_utc_now)
    operation_count: int = 0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def touch(self) -> None:
        """Update activity timestamp and increment the operation counter."""
        self.last_used_at = _utc_now()
        self.operation_count += 1

    async def to_summary(self, *, include_page: bool = True) -> SessionSummary:
        """Build a serializable summary snapshot of this session."""
        active_url: str | None = None
        active_title: str | None = None
        if include_page:
            try:
                info = await self.connection.page_info()
                raw_url = info.get("url")
                raw_title = info.get("title")
                active_url = raw_url if isinstance(raw_url, str) else None
                active_title = raw_title if isinstance(raw_title, str) else None
            except (OSError, RuntimeError, TimeoutError, ValueError):
                active_url = None
                active_title = None
        return SessionSummary(
            session_id=self.session_id,
            mode=self.connection.mode,
            browser_id=self.connection.browser_id,
            connection_id=self.connection.connection_id,
            created_at=self.created_at,
            last_used_at=self.last_used_at,
            operation_count=self.operation_count,
            active_tab_id=self.connection.active_tab_id,
            active_url=active_url,
            active_title=active_title,
        )

    async def build_info(self, options: SessionInfoOptions | None = None) -> SessionInfo:
        """Build a detailed status snapshot without taking the lock or touching the session."""
        resolved = options or SessionInfoOptions()
        connected = self.connection.snapshot().connected
        summary = await self.to_summary(include_page=connected)
        snapshot = self.connection.snapshot()
        if not snapshot.connected:
            state = SessionState.DISCONNECTED
        elif self.lock.locked():
            state = SessionState.BUSY
        else:
            state = SessionState.IDLE
        config = self.config.to_dict()
        config["proxy"] = redact_proxy(self.config.proxy)
        return SessionInfo(
            summary=summary,
            state=state,
            connected=snapshot.connected,
            uptime_ms=_elapsed_ms(self.created_at),
            idle_ms=_elapsed_ms(self.last_used_at),
            config=config,
            tab_count=len(snapshot.tabs),
            tabs=snapshot.tabs if resolved.include_tabs else None,
        )


class SessionManager:
    """Thread-safe/async-safe registry mapping session IDs to CDP connections."""

    def __init__(
        self,
        driver: BrowserDriverProtocol,
        *,
        default_config: SessionConfig | None = None,
    ) -> None:
        """Initialize the manager with a browser driver and default session config."""
        self._driver = driver
        self._default_config = default_config or SessionConfig()
        self._sessions: dict[str, SessionRecord] = {}
        self._registry_lock = asyncio.Lock()

    @property
    def session_count(self) -> int:
        """Return the number of active sessions."""
        return len(self._sessions)

    async def create_session(
        self,
        session_id: str,
        config: SessionConfig | None = None,
    ) -> SessionRecord:
        """Create and connect a new session, failing if session_id already exists."""
        resolved = config or self._default_config
        resolved.validate()
        async with self._registry_lock:
            if session_id in self._sessions:
                raise SessionAlreadyExistsError(session_id)
            connection = await self._driver.connect(resolved)
            record = SessionRecord(
                session_id=session_id,
                config=resolved,
                connection=connection,
            )
            self._sessions[session_id] = record
            return record

    async def get_session(self, session_id: str) -> SessionRecord:
        """Return an existing session or raise SessionNotFoundError."""
        async with self._registry_lock:
            record = self._sessions.get(session_id)
            if record is None:
                raise SessionNotFoundError(session_id)
            return record

    async def get_or_create_session(
        self,
        session_id: str,
        config: SessionConfig | None = None,
    ) -> SessionRecord:
        """Return an existing session or lazily create one on first use (Policy A)."""
        async with self._registry_lock:
            existing = self._sessions.get(session_id)
            if existing is not None:
                return existing
            resolved = config or self._default_config
            resolved.validate()
            connection = await self._driver.connect(resolved)
            record = SessionRecord(
                session_id=session_id,
                config=resolved,
                connection=connection,
            )
            self._sessions[session_id] = record
            return record

    async def list_sessions(self) -> list[SessionSummary]:
        """Return summaries for all active sessions."""
        async with self._registry_lock:
            records = list(self._sessions.values())
        return [await record.to_summary(include_page=True) for record in records]

    async def close_session(self, session_id: str) -> SessionSummary:
        """Close a session and release its underlying CDP connection."""
        async with self._registry_lock:
            record = self._sessions.pop(session_id, None)
            if record is None:
                raise SessionNotFoundError(session_id)
        summary = await record.to_summary(include_page=False)
        async with record.lock:
            await record.connection.close()
        return summary

    async def close_all(self) -> None:
        """Close all active sessions and shared driver processes during shutdown."""
        async with self._registry_lock:
            records = list(self._sessions.values())
            self._sessions.clear()
        for record in records:
            async with record.lock:
                try:
                    await record.connection.close()
                except (OSError, RuntimeError, TimeoutError):
                    continue
        await self._driver.shutdown()
