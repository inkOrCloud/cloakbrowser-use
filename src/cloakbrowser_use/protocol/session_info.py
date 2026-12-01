# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Detailed session runtime status contracts returned by ``session.info``."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.session import SessionSummary

if TYPE_CHECKING:
    from collections.abc import Mapping

REDACTED = "***"
_USERINFO_PATTERN = re.compile(r"^(?P<scheme>[A-Za-z][A-Za-z0-9+.\-]*://)?[^/@]*@")


class SessionState(str, Enum):
    """Coarse runtime state of a service-layer session."""

    IDLE = "idle"
    BUSY = "busy"
    DISCONNECTED = "disconnected"


def redact_proxy(proxy: str | None) -> str | None:
    """Replace credentials embedded in a proxy URL with a placeholder."""
    if proxy is None:
        return None
    return _USERINFO_PATTERN.sub(
        lambda match: f"{match.group('scheme') or ''}{REDACTED}@",
        proxy,
        count=1,
    )


def _invalid(message: str, field_name: str) -> InvalidRequestError:
    return InvalidRequestError(message, details={"field": field_name})


def _get_str(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string."
    raise _invalid(msg, key)


def _get_optional_str(raw: Mapping[str, object], key: str) -> str | None:
    value = raw.get(key)
    if value is None or isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string or null."
    raise _invalid(msg, key)


def _get_bool(raw: Mapping[str, object], key: str) -> bool:
    value = raw.get(key)
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean."
    raise _invalid(msg, key)


def _get_int(raw: Mapping[str, object], key: str) -> int:
    value = raw.get(key)
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be an integer."
    raise _invalid(msg, key)


@dataclass(frozen=True)
class SessionInfoOptions:
    """Options controlling the detail level of ``session.info``."""

    include_tabs: bool = True

    def to_params(self) -> dict[str, object]:
        """Serialize options to ``session.info`` request parameters."""
        return {"include_tabs": self.include_tabs}


@dataclass(frozen=True)
class TabStatus:
    """Cached runtime status of a single tab inside a session."""

    tab_id: str
    index: int
    active: bool
    url: str
    closed: bool
    ref_count: int
    ref_snapshot_id: str | None
    dialog_pending: bool
    dialog_armed: bool

    def to_dict(self) -> dict[str, object]:
        """Serialize the tab status to a JSON-compatible dictionary."""
        return {
            "tab_id": self.tab_id,
            "index": self.index,
            "active": self.active,
            "url": self.url,
            "closed": self.closed,
            "ref_count": self.ref_count,
            "ref_snapshot_id": self.ref_snapshot_id,
            "dialog_pending": self.dialog_pending,
            "dialog_armed": self.dialog_armed,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> TabStatus:
        """Deserialize a TabStatus from a JSON-compatible mapping."""
        return cls(
            tab_id=_get_str(raw, "tab_id"),
            index=_get_int(raw, "index"),
            active=_get_bool(raw, "active"),
            url=_get_str(raw, "url"),
            closed=_get_bool(raw, "closed"),
            ref_count=_get_int(raw, "ref_count"),
            ref_snapshot_id=_get_optional_str(raw, "ref_snapshot_id"),
            dialog_pending=_get_bool(raw, "dialog_pending"),
            dialog_armed=_get_bool(raw, "dialog_armed"),
        )


def _parse_tabs(raw: Mapping[str, object]) -> list[TabStatus] | None:
    value = raw.get("tabs")
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        msg = "Field 'tabs' must be a list of objects or null."
        raise _invalid(msg, "tabs")
    return [TabStatus.from_dict(item) for item in value]


def _parse_config(raw: Mapping[str, object]) -> dict[str, object]:
    value = raw.get("config")
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return dict(value)
    msg = "Field 'config' must be an object."
    raise _invalid(msg, "config")


@dataclass(frozen=True)
class SessionInfo:
    """Session summary extended with runtime state, configuration, and tab status."""

    summary: SessionSummary
    state: SessionState
    connected: bool
    uptime_ms: int
    idle_ms: int
    config: dict[str, object]
    tab_count: int
    tabs: list[TabStatus] | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize to a flat dictionary that is a superset of ``SessionSummary``."""
        payload = self.summary.to_dict()
        payload.update(
            {
                "state": self.state.value,
                "connected": self.connected,
                "uptime_ms": self.uptime_ms,
                "idle_ms": self.idle_ms,
                "config": dict(self.config),
                "tab_count": self.tab_count,
                "tabs": [tab.to_dict() for tab in self.tabs] if self.tabs is not None else None,
            }
        )
        return payload

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> SessionInfo:
        """Deserialize a SessionInfo from a JSON-compatible mapping."""
        state_raw = _get_str(raw, "state")
        try:
            state = SessionState(state_raw)
        except ValueError as exc:
            msg = f"Unsupported session state: {state_raw}"
            raise _invalid(msg, "state") from exc
        return cls(
            summary=SessionSummary.from_dict(raw),
            state=state,
            connected=_get_bool(raw, "connected"),
            uptime_ms=_get_int(raw, "uptime_ms"),
            idle_ms=_get_int(raw, "idle_ms"),
            config=_parse_config(raw),
            tab_count=_get_int(raw, "tab_count"),
            tabs=_parse_tabs(raw),
        )
