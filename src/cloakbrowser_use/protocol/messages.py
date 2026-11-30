# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Request, response, and daemon status message contracts."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from uuid import uuid4

from cloakbrowser_use.protocol.errors import ErrorCode, InvalidRequestError
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFAULT_TIMEOUT_MS = 30_000


def _new_request_id() -> str:
    return f"req_{uuid4().hex[:12]}"


def _require_str(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value:
        msg = f"Field '{key}' must be a non-empty string."
        raise InvalidRequestError(msg, details={"field": key})
    return value


def _optional_str(raw: Mapping[str, object], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string or null."
    raise InvalidRequestError(msg, details={"field": key})


def _dict_field(raw: Mapping[str, object], key: str) -> dict[str, object]:
    value = raw.get(key)
    if value is None:
        return {}
    if isinstance(value, dict) and all(isinstance(k, str) for k in value):
        return dict(value)
    msg = f"Field '{key}' must be a JSON object."
    raise InvalidRequestError(msg, details={"field": key})


def _parse_json_mapping(line: str) -> Mapping[str, object]:
    try:
        parsed = json.loads(line)
    except json.JSONDecodeError as exc:
        msg = "Malformed JSON payload."
        raise InvalidRequestError(msg, details={"reason": str(exc)}) from exc
    if not isinstance(parsed, dict):
        msg = "JSON message must be an object."
        raise InvalidRequestError(msg)
    return parsed


@dataclass(frozen=True)
class ErrorDetail:
    """Structured error payload included in failed ActionResponse envelopes."""

    code: ErrorCode
    message: str
    details: dict[str, object] | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize the error detail to a JSON-compatible dictionary."""
        return {
            "code": self.code.value,
            "message": self.message,
            "details": dict(self.details) if self.details is not None else None,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ErrorDetail:
        """Deserialize an ErrorDetail from a mapping."""
        code_raw = _require_str(raw, "code")
        try:
            code = ErrorCode(code_raw)
        except ValueError as exc:
            msg = f"Unknown error code: {code_raw}"
            raise InvalidRequestError(msg, details={"field": "code"}) from exc
        message = _require_str(raw, "message")
        raw_details = raw.get("details")
        details: dict[str, object] | None = None
        if raw_details is not None:
            if not isinstance(raw_details, dict):
                msg = "Field 'details' must be an object or null."
                raise InvalidRequestError(msg, details={"field": "details"})
            details = dict(raw_details)
        return cls(code=code, message=message, details=details)


@dataclass(frozen=True)
class ActionRequest:
    """Structured action invocation sent from interaction layer to service layer."""

    action: str
    session_id: str | None = DEFAULT_SESSION_ID
    params: dict[str, object] = field(default_factory=dict)
    request_id: str = field(default_factory=_new_request_id)
    timeout_ms: int = DEFAULT_TIMEOUT_MS

    def to_dict(self) -> dict[str, object]:
        """Serialize the request to a JSON-compatible dictionary."""
        return {
            "request_id": self.request_id,
            "session_id": self.session_id,
            "action": self.action,
            "params": dict(self.params),
            "timeout_ms": self.timeout_ms,
        }

    def to_json_line(self) -> str:
        """Serialize the request as an NDJSON line."""
        return f"{json.dumps(self.to_dict())}\n"

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ActionRequest:
        """Deserialize and validate an ActionRequest from a mapping."""
        action = _require_str(raw, "action")
        session_id = _optional_str(raw, "session_id")
        if "session_id" not in raw:
            session_id = DEFAULT_SESSION_ID
        params = _dict_field(raw, "params")
        request_id = _optional_str(raw, "request_id") or _new_request_id()
        timeout_raw = raw.get("timeout_ms", DEFAULT_TIMEOUT_MS)
        if isinstance(timeout_raw, bool) or not isinstance(timeout_raw, int) or timeout_raw <= 0:
            msg = "Field 'timeout_ms' must be a positive integer."
            raise InvalidRequestError(msg, details={"field": "timeout_ms"})
        return cls(
            action=action,
            session_id=session_id,
            params=params,
            request_id=request_id,
            timeout_ms=timeout_raw,
        )

    @classmethod
    def from_json_line(cls, line: str) -> ActionRequest:
        """Parse an NDJSON line into an ActionRequest."""
        return cls.from_dict(_parse_json_mapping(line))


@dataclass(frozen=True)
class ActionResponse:
    """Structured response envelope returned by the service layer."""

    ok: bool
    request_id: str
    action: str
    session_id: str | None = None
    data: dict[str, object] | None = None
    error: ErrorDetail | None = None
    meta: dict[str, object] = field(default_factory=dict)

    @classmethod
    def success(
        cls,
        request: ActionRequest,
        data: dict[str, object] | None = None,
        meta: dict[str, object] | None = None,
    ) -> ActionResponse:
        """Construct a successful response for the given request."""
        return cls(
            ok=True,
            request_id=request.request_id,
            action=request.action,
            session_id=request.session_id,
            data=data if data is not None else {},
            error=None,
            meta=meta if meta is not None else {},
        )

    @classmethod
    def failure(
        cls,
        request: ActionRequest,
        error: ErrorDetail,
        meta: dict[str, object] | None = None,
    ) -> ActionResponse:
        """Construct an error response for the given request."""
        return cls(
            ok=False,
            request_id=request.request_id,
            action=request.action,
            session_id=request.session_id,
            data=None,
            error=error,
            meta=meta if meta is not None else {},
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize the response envelope to a JSON-compatible dictionary."""
        return {
            "ok": self.ok,
            "request_id": self.request_id,
            "session_id": self.session_id,
            "action": self.action,
            "data": dict(self.data) if self.data is not None else None,
            "error": self.error.to_dict() if self.error is not None else None,
            "meta": dict(self.meta),
        }

    def to_json_line(self) -> str:
        """Serialize the response as an NDJSON line."""
        return f"{json.dumps(self.to_dict())}\n"

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ActionResponse:
        """Deserialize an ActionResponse from a mapping."""
        ok = raw.get("ok")
        if not isinstance(ok, bool):
            msg = "Field 'ok' must be a boolean."
            raise InvalidRequestError(msg, details={"field": "ok"})
        request_id = _require_str(raw, "request_id")
        action = _require_str(raw, "action")
        session_id = _optional_str(raw, "session_id")
        raw_data = raw.get("data")
        data: dict[str, object] | None = None
        if raw_data is not None:
            if not isinstance(raw_data, dict):
                msg = "Field 'data' must be an object or null."
                raise InvalidRequestError(msg, details={"field": "data"})
            data = dict(raw_data)
        raw_error = raw.get("error")
        error: ErrorDetail | None = None
        if raw_error is not None:
            if not isinstance(raw_error, dict):
                msg = "Field 'error' must be an object or null."
                raise InvalidRequestError(msg, details={"field": "error"})
            error = ErrorDetail.from_dict(raw_error)
        meta = _dict_field(raw, "meta")
        return cls(
            ok=ok,
            request_id=request_id,
            action=action,
            session_id=session_id,
            data=data,
            error=error,
            meta=meta,
        )

    @classmethod
    def from_json_line(cls, line: str) -> ActionResponse:
        """Parse an NDJSON line into an ActionResponse."""
        return cls.from_dict(_parse_json_mapping(line))


@dataclass(frozen=True)
class DaemonStatus:
    """Status snapshot for the local background service daemon."""

    running: bool
    socket_path: str
    pid: int | None = None
    version: str | None = None
    session_count: int = 0

    def to_dict(self) -> dict[str, object]:
        """Serialize daemon status to a JSON-compatible dictionary."""
        return {
            "running": self.running,
            "socket_path": self.socket_path,
            "pid": self.pid,
            "version": self.version,
            "session_count": self.session_count,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> DaemonStatus:
        """Deserialize a DaemonStatus from a mapping."""
        running = raw.get("running")
        if not isinstance(running, bool):
            msg = "Field 'running' must be a boolean."
            raise InvalidRequestError(msg, details={"field": "running"})
        socket_path = _require_str(raw, "socket_path")
        pid = raw.get("pid")
        if pid is not None and (isinstance(pid, bool) or not isinstance(pid, int)):
            msg = "Field 'pid' must be an integer or null."
            raise InvalidRequestError(msg, details={"field": "pid"})
        session_count = raw.get("session_count", 0)
        if isinstance(session_count, bool) or not isinstance(session_count, int):
            msg = "Field 'session_count' must be an integer."
            raise InvalidRequestError(msg, details={"field": "session_count"})
        return cls(
            running=running,
            socket_path=socket_path,
            pid=pid,
            version=_optional_str(raw, "version"),
            session_count=session_count,
        )
