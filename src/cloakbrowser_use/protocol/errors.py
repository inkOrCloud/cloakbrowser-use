# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared error codes and exception classes for cloakbrowser-use."""

from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    """Machine-readable error codes returned across interaction and service layers."""

    INVALID_REQUEST = "INVALID_REQUEST"
    ACTION_NOT_FOUND = "ACTION_NOT_FOUND"
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"
    SESSION_ALREADY_EXISTS = "SESSION_ALREADY_EXISTS"
    SESSION_NOT_STARTED = "SESSION_NOT_STARTED"
    TAB_NOT_FOUND = "TAB_NOT_FOUND"
    ELEMENT_NOT_FOUND = "ELEMENT_NOT_FOUND"
    ELEMENT_NOT_ACTIONABLE = "ELEMENT_NOT_ACTIONABLE"
    TIMEOUT = "TIMEOUT"
    EVAL_ERROR = "EVAL_ERROR"
    CLOAKBROWSER_NOT_INSTALLED = "CLOAKBROWSER_NOT_INSTALLED"
    DAEMON_UNAVAILABLE = "DAEMON_UNAVAILABLE"
    TRANSPORT_ERROR = "TRANSPORT_ERROR"
    EXECUTION_ERROR = "EXECUTION_ERROR"


class CloakBrowserUseError(RuntimeError):
    """Base exception carrying a structured ErrorCode."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        details: dict[str, object] | None = None,
    ) -> None:
        """Initialize the error with a machine-readable code and message."""
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


class InvalidRequestError(CloakBrowserUseError):
    """Raised when an action request or configuration payload is invalid."""

    def __init__(self, message: str, details: dict[str, object] | None = None) -> None:
        """Initialize an INVALID_REQUEST error."""
        super().__init__(ErrorCode.INVALID_REQUEST, message, details=details)


class ActionNotFoundError(CloakBrowserUseError):
    """Raised when an unknown action name is requested."""

    def __init__(self, action: str) -> None:
        """Initialize an ACTION_NOT_FOUND error for the given action name."""
        msg = f"Unknown action: {action}"
        super().__init__(ErrorCode.ACTION_NOT_FOUND, msg, details={"action": action})


class SessionNotFoundError(CloakBrowserUseError):
    """Raised when an explicit session lookup fails."""

    def __init__(self, session_id: str) -> None:
        """Initialize a SESSION_NOT_FOUND error for the given session ID."""
        msg = f"Session not found: {session_id}"
        super().__init__(ErrorCode.SESSION_NOT_FOUND, msg, details={"session_id": session_id})


class SessionAlreadyExistsError(CloakBrowserUseError):
    """Raised when creating a session with an already active session ID."""

    def __init__(self, session_id: str) -> None:
        """Initialize a SESSION_ALREADY_EXISTS error for the given session ID."""
        msg = f"Session already exists: {session_id}"
        super().__init__(
            ErrorCode.SESSION_ALREADY_EXISTS,
            msg,
            details={"session_id": session_id},
        )


class SessionNotStartedError(CloakBrowserUseError):
    """Raised when a session or connection is accessed before initialization."""

    def __init__(self, target_name: str) -> None:
        """Initialize a SESSION_NOT_STARTED error."""
        msg = f"{target_name} is not started."
        super().__init__(ErrorCode.SESSION_NOT_STARTED, msg, details={"target": target_name})


class TabNotFoundError(CloakBrowserUseError):
    """Raised when a requested tab ID does not exist in the session."""

    def __init__(self, tab_id: str, session_id: str | None = None) -> None:
        """Initialize a TAB_NOT_FOUND error for the given tab ID."""
        msg = f"Tab not found: {tab_id}"
        details: dict[str, object] = {"tab_id": tab_id}
        if session_id is not None:
            details["session_id"] = session_id
        super().__init__(ErrorCode.TAB_NOT_FOUND, msg, details=details)


class ElementNotFoundError(CloakBrowserUseError):
    """Raised when a requested element ref or selector cannot be resolved."""

    def __init__(
        self,
        target: str,
        *,
        reason: str | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        """Initialize an ELEMENT_NOT_FOUND error for the given target ref or selector."""
        msg = reason or f"Element not found: {target}"
        merged: dict[str, object] = {"target": target}
        if details is not None:
            merged.update(details)
        super().__init__(ErrorCode.ELEMENT_NOT_FOUND, msg, details=merged)


class ElementNotActionableError(CloakBrowserUseError):
    """Raised when a target element is hidden, zero-size, disabled, or covered."""

    def __init__(
        self,
        target: str,
        *,
        reason: str | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        """Initialize an ELEMENT_NOT_ACTIONABLE error for the given target."""
        msg = reason or f"Element is not actionable: {target}"
        merged: dict[str, object] = {"target": target}
        if details is not None:
            merged.update(details)
        super().__init__(ErrorCode.ELEMENT_NOT_ACTIONABLE, msg, details=merged)


class ActionTimeoutError(CloakBrowserUseError):
    """Raised when an interaction or wait condition exceeds its timeout."""

    def __init__(
        self,
        action: str,
        timeout_ms: int,
        *,
        reason: str | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        """Initialize a TIMEOUT error for the timed-out action."""
        msg = reason or f"Action '{action}' timed out after {timeout_ms} ms."
        merged: dict[str, object] = {"action": action, "timeout_ms": timeout_ms}
        if details is not None:
            merged.update(details)
        super().__init__(ErrorCode.TIMEOUT, msg, details=merged)


class EvalError(CloakBrowserUseError):
    """Raised when JavaScript evaluation throws or returns an unserializable value."""

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        """Initialize an EVAL_ERROR error."""
        super().__init__(ErrorCode.EVAL_ERROR, message, details=details)


class CloakBrowserNotInstalledError(CloakBrowserUseError):
    """Raised when cloakbrowser or playwright is not installed in the service environment."""

    def __init__(self, package_name: str = "cloakbrowser") -> None:
        """Initialize a CLOAKBROWSER_NOT_INSTALLED error."""
        msg = (
            f"{package_name} is required in the service runtime. "
            f"Install it with: pip install {package_name}"
        )
        super().__init__(
            ErrorCode.CLOAKBROWSER_NOT_INSTALLED,
            msg,
            details={"package": package_name},
        )


class DaemonUnavailableError(CloakBrowserUseError):
    """Raised when the background daemon cannot be reached or started."""

    def __init__(self, socket_path: str, reason: str) -> None:
        """Initialize a DAEMON_UNAVAILABLE error."""
        msg = f"Daemon unavailable at {socket_path}: {reason}"
        super().__init__(
            ErrorCode.DAEMON_UNAVAILABLE,
            msg,
            details={"socket_path": socket_path, "reason": reason},
        )


class TransportError(CloakBrowserUseError):
    """Raised when an IPC or transport failure occurs."""

    def __init__(self, message: str, details: dict[str, object] | None = None) -> None:
        """Initialize a TRANSPORT_ERROR error."""
        super().__init__(ErrorCode.TRANSPORT_ERROR, message, details=details)
