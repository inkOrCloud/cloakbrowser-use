# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared protocol models, error codes, and message envelopes."""

from __future__ import annotations

from cloakbrowser_use.protocol.errors import (
    ActionNotFoundError,
    CloakBrowserNotInstalledError,
    CloakBrowserUseError,
    DaemonUnavailableError,
    ErrorCode,
    InvalidRequestError,
    SessionAlreadyExistsError,
    SessionNotFoundError,
    SessionNotStartedError,
    TabNotFoundError,
    TransportError,
)
from cloakbrowser_use.protocol.messages import (
    DEFAULT_TIMEOUT_MS,
    ActionRequest,
    ActionResponse,
    DaemonStatus,
    ErrorDetail,
)
from cloakbrowser_use.protocol.session import (
    DEFAULT_SESSION_ID,
    SessionConfig,
    SessionMode,
    SessionSummary,
    TabInfo,
)

__all__ = [
    "DEFAULT_SESSION_ID",
    "DEFAULT_TIMEOUT_MS",
    "ActionNotFoundError",
    "ActionRequest",
    "ActionResponse",
    "CloakBrowserNotInstalledError",
    "CloakBrowserUseError",
    "DaemonStatus",
    "DaemonUnavailableError",
    "ErrorCode",
    "ErrorDetail",
    "InvalidRequestError",
    "SessionAlreadyExistsError",
    "SessionConfig",
    "SessionMode",
    "SessionNotFoundError",
    "SessionNotStartedError",
    "SessionSummary",
    "TabInfo",
    "TabNotFoundError",
    "TransportError",
]
