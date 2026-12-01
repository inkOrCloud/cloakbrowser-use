# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared protocol models, error codes, and message envelopes."""

from __future__ import annotations

from cloakbrowser_use.protocol.errors import (
    ActionNotFoundError,
    CloakBrowserNotInstalledError,
    CloakBrowserUseError,
    DaemonUnavailableError,
    ElementNotFoundError,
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
from cloakbrowser_use.protocol.page import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    ActiveElementInfo,
    AxTreeOptions,
    DomFormat,
    DomSnapshotOptions,
    ElementRefEntry,
    FrameInfo,
    PageState,
    ScrollState,
    ViewportState,
)
from cloakbrowser_use.protocol.session import (
    DEFAULT_SESSION_ID,
    SessionConfig,
    SessionMode,
    SessionSummary,
    TabInfo,
)

__all__ = [
    "DEFAULT_AXTREE_MAX_DEPTH",
    "DEFAULT_AXTREE_MAX_NODES",
    "DEFAULT_DOM_MAX_CHARS",
    "DEFAULT_DOM_MAX_DEPTH",
    "DEFAULT_DOM_MAX_NODES",
    "DEFAULT_SESSION_ID",
    "DEFAULT_TIMEOUT_MS",
    "ActionNotFoundError",
    "ActionRequest",
    "ActionResponse",
    "ActiveElementInfo",
    "AxTreeOptions",
    "CloakBrowserNotInstalledError",
    "CloakBrowserUseError",
    "DaemonStatus",
    "DaemonUnavailableError",
    "DomFormat",
    "DomSnapshotOptions",
    "ElementNotFoundError",
    "ElementRefEntry",
    "ErrorCode",
    "ErrorDetail",
    "FrameInfo",
    "InvalidRequestError",
    "PageState",
    "ScrollState",
    "SessionAlreadyExistsError",
    "SessionConfig",
    "SessionMode",
    "SessionNotFoundError",
    "SessionNotStartedError",
    "SessionSummary",
    "TabInfo",
    "TabNotFoundError",
    "TransportError",
    "ViewportState",
]
