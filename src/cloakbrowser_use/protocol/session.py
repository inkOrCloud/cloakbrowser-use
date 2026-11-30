# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Session configuration and summary contracts shared across layers."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFAULT_SESSION_ID = "default"
ProcessKey = tuple[bool, bool, bool, str | None, tuple[str, ...]]


class SessionMode(str, Enum):
    """Underlying browser process and CDP connection mode for a session."""

    LAUNCH_SHARED = "launch_shared"
    LAUNCH_ISOLATED = "launch_isolated"
    CDP = "cdp"


def _as_optional_str(raw: Mapping[str, object], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string or null."
    raise InvalidRequestError(msg, details={"field": key})


def _as_bool(raw: Mapping[str, object], key: str, *, default: bool) -> bool:
    value = raw.get(key, default)
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean."
    raise InvalidRequestError(msg, details={"field": key})


def _as_viewport(raw: Mapping[str, object]) -> dict[str, int] | None:
    value = raw.get("viewport")
    if value is None:
        return None
    if not isinstance(value, dict):
        msg = "Field 'viewport' must be an object with integer width and height."
        raise InvalidRequestError(msg, details={"field": "viewport"})
    width = value.get("width")
    height = value.get("height")
    if (
        isinstance(width, bool)
        or isinstance(height, bool)
        or not isinstance(width, int)
        or not isinstance(height, int)
    ):
        msg = "Viewport 'width' and 'height' must be integers."
        raise InvalidRequestError(msg, details={"field": "viewport"})
    return {"width": width, "height": height}


def _as_str_list(raw: Mapping[str, object], key: str) -> list[str]:
    value = raw.get(key)
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        msg = f"Field '{key}' must be a list of strings."
        raise InvalidRequestError(msg, details={"field": key})
    return list(value)


def _resolve_mode(
    raw: Mapping[str, object],
    cdp_url: str | None,
    user_data_dir: str | None,
) -> SessionMode:
    raw_mode = raw.get("mode")
    if raw_mode is None:
        if cdp_url is not None:
            return SessionMode.CDP
        if user_data_dir is not None:
            return SessionMode.LAUNCH_ISOLATED
        return SessionMode.LAUNCH_SHARED
    if isinstance(raw_mode, SessionMode):
        return raw_mode
    if isinstance(raw_mode, str):
        try:
            return SessionMode(raw_mode)
        except ValueError as exc:
            msg = f"Unsupported session mode: {raw_mode}"
            raise InvalidRequestError(msg, details={"field": "mode"}) from exc
    msg = "Field 'mode' must be a valid session mode string."
    raise InvalidRequestError(msg, details={"field": "mode"})


@dataclass
class SessionConfig:
    """Configuration describing how a session connects to CloakBrowser."""

    mode: SessionMode = SessionMode.LAUNCH_SHARED
    cdp_url: str | None = None
    headless: bool = True
    humanize: bool = True
    geoip: bool = False
    proxy: str | None = None
    user_data_dir: str | None = None
    locale: str | None = None
    timezone: str | None = None
    viewport: dict[str, int] | None = None
    args: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Normalize enum values and validate configuration invariants."""
        if not isinstance(self.mode, SessionMode):
            self.mode = SessionMode(self.mode)
        self.validate()

    def validate(self) -> None:
        """Validate compatibility between session mode and connection options."""
        if self.mode is SessionMode.CDP:
            if not self.cdp_url:
                msg = "cdp_url is required when session mode is 'cdp'."
                raise InvalidRequestError(msg, details={"field": "cdp_url"})
            if self.user_data_dir is not None:
                msg = "user_data_dir cannot be combined with session mode 'cdp'."
                raise InvalidRequestError(msg, details={"field": "user_data_dir"})
            return

        if self.cdp_url is not None:
            msg = f"cdp_url cannot be combined with session mode '{self.mode.value}'."
            raise InvalidRequestError(msg, details={"field": "cdp_url"})

        if self.mode is SessionMode.LAUNCH_SHARED and self.user_data_dir is not None:
            msg = (
                "user_data_dir is not supported in 'launch_shared' mode; "
                "use 'launch_isolated' for persistent profile directories."
            )
            raise InvalidRequestError(msg, details={"field": "user_data_dir"})

    def to_process_launch_kwargs(self) -> dict[str, object]:
        """Build process-level keyword arguments for launching a Chromium instance."""
        kwargs: dict[str, object] = {
            "headless": self.headless,
            "humanize": self.humanize,
            "geoip": self.geoip,
        }
        if self.proxy is not None:
            kwargs["proxy"] = self.proxy
        if self.args:
            kwargs["args"] = list(self.args)
        return kwargs

    def to_context_kwargs(self) -> dict[str, object]:
        """Build context-level keyword arguments for creating an isolated BrowserContext."""
        kwargs: dict[str, object] = {}
        if self.locale is not None:
            kwargs["locale"] = self.locale
        if self.timezone is not None:
            kwargs["timezone_id"] = self.timezone
        if self.viewport is not None:
            kwargs["viewport"] = dict(self.viewport)
        return kwargs

    def to_launch_kwargs(self) -> dict[str, object]:
        """Build keyword arguments accepted by CloakBrowser launch functions."""
        kwargs = self.to_process_launch_kwargs()
        for key in ("locale", "timezone", "viewport"):
            value = getattr(self, key)
            if value is not None:
                kwargs[key] = dict(value) if isinstance(value, dict) else value
        return kwargs

    def process_key(self) -> ProcessKey:
        """Return a hashable key identifying compatible shared Chromium processes."""
        return (
            self.headless,
            self.humanize,
            self.geoip,
            self.proxy,
            tuple(self.args),
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize session configuration to a JSON-compatible dictionary."""
        return {
            "mode": self.mode.value,
            "cdp_url": self.cdp_url,
            "headless": self.headless,
            "humanize": self.humanize,
            "geoip": self.geoip,
            "proxy": self.proxy,
            "user_data_dir": self.user_data_dir,
            "locale": self.locale,
            "timezone": self.timezone,
            "viewport": dict(self.viewport) if self.viewport is not None else None,
            "args": list(self.args),
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> SessionConfig:
        """Deserialize a SessionConfig from a JSON-compatible mapping."""
        cdp_url = _as_optional_str(raw, "cdp_url")
        user_data_dir = _as_optional_str(raw, "user_data_dir")
        mode = _resolve_mode(raw, cdp_url, user_data_dir)
        return cls(
            mode=mode,
            cdp_url=cdp_url,
            headless=_as_bool(raw, "headless", default=True),
            humanize=_as_bool(raw, "humanize", default=True),
            geoip=_as_bool(raw, "geoip", default=False),
            proxy=_as_optional_str(raw, "proxy"),
            user_data_dir=user_data_dir,
            locale=_as_optional_str(raw, "locale"),
            timezone=_as_optional_str(raw, "timezone"),
            viewport=_as_viewport(raw),
            args=_as_str_list(raw, "args"),
        )


@dataclass(frozen=True)
class TabInfo:
    """Observable metadata for a single browser tab within a session."""

    tab_id: str
    url: str
    title: str
    active: bool
    index: int

    def to_dict(self) -> dict[str, object]:
        """Serialize the tab info to a JSON-compatible dictionary."""
        return {
            "tab_id": self.tab_id,
            "url": self.url,
            "title": self.title,
            "active": self.active,
            "index": self.index,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> TabInfo:
        """Deserialize a TabInfo from a JSON-compatible mapping."""
        tab_id = _as_optional_str(raw, "tab_id")
        url = _as_optional_str(raw, "url")
        title = _as_optional_str(raw, "title")
        active = raw.get("active")
        index = raw.get("index")
        if (
            tab_id is None
            or url is None
            or title is None
            or not isinstance(active, bool)
            or isinstance(index, bool)
            or not isinstance(index, int)
        ):
            msg = "Invalid TabInfo payload."
            raise InvalidRequestError(msg)
        return cls(
            tab_id=tab_id,
            url=url,
            title=title,
            active=active,
            index=index,
        )


@dataclass(frozen=True)
class SessionSummary:
    """Observable metadata for an active service-layer browser session."""

    session_id: str
    mode: SessionMode
    browser_id: str
    connection_id: str
    created_at: str
    last_used_at: str
    operation_count: int
    active_tab_id: str | None = None
    active_url: str | None = None
    active_title: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize the session summary to a JSON-compatible dictionary."""
        return {
            "session_id": self.session_id,
            "mode": self.mode.value,
            "browser_id": self.browser_id,
            "connection_id": self.connection_id,
            "created_at": self.created_at,
            "last_used_at": self.last_used_at,
            "operation_count": self.operation_count,
            "active_tab_id": self.active_tab_id,
            "active_url": self.active_url,
            "active_title": self.active_title,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> SessionSummary:
        """Deserialize a SessionSummary from a JSON-compatible mapping."""
        session_id = _as_optional_str(raw, "session_id")
        browser_id = _as_optional_str(raw, "browser_id")
        connection_id = _as_optional_str(raw, "connection_id")
        created_at = _as_optional_str(raw, "created_at")
        last_used_at = _as_optional_str(raw, "last_used_at")
        mode_raw = _as_optional_str(raw, "mode")
        op_count = raw.get("operation_count")
        if (
            session_id is None
            or browser_id is None
            or connection_id is None
            or created_at is None
            or last_used_at is None
            or mode_raw is None
            or isinstance(op_count, bool)
            or not isinstance(op_count, int)
        ):
            msg = "Invalid SessionSummary payload."
            raise InvalidRequestError(msg)
        return cls(
            session_id=session_id,
            mode=SessionMode(mode_raw),
            browser_id=browser_id,
            connection_id=connection_id,
            created_at=created_at,
            last_used_at=last_used_at,
            operation_count=op_count,
            active_tab_id=_as_optional_str(raw, "active_tab_id"),
            active_url=_as_optional_str(raw, "active_url"),
            active_title=_as_optional_str(raw, "active_title"),
        )
