# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Agent-facing interaction layer: CLI, sync/async SDK clients, and transports."""

from __future__ import annotations

from cloakbrowser_use.interaction.client import (
    AgentClient,
    AsyncAgentClient,
    AsyncSessionProxy,
    SessionProxy,
)
from cloakbrowser_use.interaction.formatter import format_daemon_status, format_response
from cloakbrowser_use.interaction.transport import (
    InProcessTransport,
    ServiceTransport,
    UnixSocketTransport,
)

__all__ = [
    "AgentClient",
    "AsyncAgentClient",
    "AsyncSessionProxy",
    "InProcessTransport",
    "ServiceTransport",
    "SessionProxy",
    "UnixSocketTransport",
    "format_daemon_status",
    "format_response",
]
