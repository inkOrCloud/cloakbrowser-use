# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Request parameter validation helpers shared by core action handlers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError, SessionNotStartedError

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext
    from cloakbrowser_use.service.session_manager import SessionRecord


def require_session(ctx: ActionContext) -> SessionRecord:
    """Return the bound session record or raise SessionNotStartedError."""
    if ctx.session is None:
        target_name = "BrowserSession"
        raise SessionNotStartedError(target_name)
    return ctx.session


def require_str_param(params: dict[str, object], key: str) -> str:
    """Return a required non-empty string parameter."""
    value = params.get(key)
    if not isinstance(value, str) or not value:
        msg = f"Parameter '{key}' must be a non-empty string."
        raise InvalidRequestError(msg, details={"param": key})
    return value


def optional_str_param(params: dict[str, object], key: str) -> str | None:
    """Return an optional string parameter or None."""
    value = params.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    msg = f"Parameter '{key}' must be a string or null."
    raise InvalidRequestError(msg, details={"param": key})


def optional_bool_param(
    params: dict[str, object],
    key: str,
    *,
    default: bool,
) -> bool:
    """Return an optional boolean parameter with a default."""
    value = params.get(key, default)
    if isinstance(value, bool):
        return value
    msg = f"Parameter '{key}' must be a boolean."
    raise InvalidRequestError(msg, details={"param": key})


def optional_dict_param(params: dict[str, object], key: str) -> dict[str, object] | None:
    """Return an optional string-keyed object parameter or None."""
    value = params.get(key)
    if value is None:
        return None
    if isinstance(value, dict) and all(isinstance(k, str) for k in value):
        return dict(value)
    msg = f"Parameter '{key}' must be an object or null."
    raise InvalidRequestError(msg, details={"param": key})
