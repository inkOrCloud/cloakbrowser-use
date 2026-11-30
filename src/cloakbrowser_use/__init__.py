# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Agent-friendly CLI and Python SDK wrapper around CloakBrowser."""

from __future__ import annotations

from cloakbrowser_use.interaction import (
    AgentClient,
    AsyncAgentClient,
    AsyncSessionProxy,
    InProcessTransport,
    ServiceTransport,
    SessionProxy,
    UnixSocketTransport,
)
from cloakbrowser_use.protocol import (
    DEFAULT_SESSION_ID,
    ActionNotFoundError,
    ActionRequest,
    ActionResponse,
    CloakBrowserNotInstalledError,
    CloakBrowserUseError,
    DaemonStatus,
    DaemonUnavailableError,
    ErrorCode,
    ErrorDetail,
    InvalidRequestError,
    SessionAlreadyExistsError,
    SessionConfig,
    SessionMode,
    SessionNotFoundError,
    SessionNotStartedError,
    SessionSummary,
    TabInfo,
    TabNotFoundError,
    TransportError,
)
from cloakbrowser_use.service import BrowserService, DaemonServer

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_SESSION_ID",
    "ActionNotFoundError",
    "ActionRequest",
    "ActionResponse",
    "AgentClient",
    "AsyncAgentClient",
    "AsyncSessionProxy",
    "BrowserService",
    "CloakBrowserNotInstalledError",
    "CloakBrowserUseError",
    "DaemonServer",
    "DaemonStatus",
    "DaemonUnavailableError",
    "ErrorCode",
    "ErrorDetail",
    "InProcessTransport",
    "InvalidRequestError",
    "ServiceTransport",
    "SessionAlreadyExistsError",
    "SessionConfig",
    "SessionMode",
    "SessionNotFoundError",
    "SessionNotStartedError",
    "SessionProxy",
    "SessionSummary",
    "TabInfo",
    "TabNotFoundError",
    "TransportError",
    "UnixSocketTransport",
    "__version__",
]
