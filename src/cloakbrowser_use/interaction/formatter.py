# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Output formatters producing structured JSON or concise agent-readable text."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.messages import ActionResponse, DaemonStatus


def format_response(response: ActionResponse, *, as_json: bool = False) -> str:
    """Format an ActionResponse for CLI stdout."""
    if as_json:
        return json.dumps(response.to_dict(), ensure_ascii=False)

    if not response.ok:
        code = response.error.code.value if response.error is not None else "UNKNOWN"
        message = response.error.message if response.error is not None else "Action failed."
        return f"ERROR [{code}]: {message}"

    lines = [f"OK {response.action}"]
    header_parts: list[str] = []
    if response.session_id is not None:
        header_parts.append(f"session={response.session_id}")
    browser_id = response.meta.get("browser_id")
    if isinstance(browser_id, str):
        header_parts.append(f"browser={browser_id}")
    connection_id = response.meta.get("connection_id")
    if isinstance(connection_id, str):
        header_parts.append(f"connection={connection_id}")
    tab_id = response.meta.get("tab_id")
    if isinstance(tab_id, str):
        header_parts.append(f"tab={tab_id}")
    if header_parts:
        lines[0] = f"{lines[0]} ({', '.join(header_parts)})"

    if response.data:
        lines.append(json.dumps(response.data, ensure_ascii=False, indent=2))
    return "\n".join(lines)


def format_daemon_status(status: DaemonStatus, *, as_json: bool = False) -> str:
    """Format a DaemonStatus snapshot for CLI stdout."""
    if as_json:
        return json.dumps(status.to_dict(), ensure_ascii=False)

    state = "running" if status.running else "stopped"
    lines = [
        f"daemon: {state}",
        f"socket: {status.socket_path}",
    ]
    if status.pid is not None:
        lines.append(f"pid: {status.pid}")
    if status.version is not None:
        lines.append(f"version: {status.version}")
    if status.running:
        lines.append(f"sessions: {status.session_count}")
    return "\n".join(lines)
