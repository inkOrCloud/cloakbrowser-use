# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Response and daemon status entrypoints for CLI stdout."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.formatter.interaction import _format_page_interaction
from cloakbrowser_use.interaction.formatter.page_views import (
    _format_page_axtree,
    _format_page_dom,
    _format_page_state,
)
from cloakbrowser_use.interaction.formatter.session_info import _format_session_info

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.messages import ActionResponse, DaemonStatus


_PAGE_INTERACTION_ACTIONS = frozenset(
    {
        "page.click",
        "page.hover",
        "page.scroll",
        "page.fill",
        "page.type",
        "page.press",
        "page.select",
        "page.check",
        "page.uncheck",
        "page.back",
        "page.forward",
        "page.reload",
        "page.wait",
        "page.screenshot",
        "page.upload",
        "page.drag",
        "page.dialog",
        "page.eval",
    }
)


def _format_header(response: ActionResponse) -> str:
    header = f"OK {response.action}"
    header_parts: list[str] = []
    if response.session_id is not None:
        header_parts.append(f"session={response.session_id}")
    for meta_key, label in (
        ("browser_id", "browser"),
        ("connection_id", "connection"),
        ("tab_id", "tab"),
    ):
        val = response.meta.get(meta_key)
        if isinstance(val, str):
            header_parts.append(f"{label}={val}")
    if header_parts:
        return f"{header} ({', '.join(header_parts)})"
    return header


def format_response(response: ActionResponse, *, as_json: bool = False) -> str:
    """Format an ActionResponse for CLI stdout."""
    if as_json:
        return json.dumps(response.to_dict(), ensure_ascii=False)

    if not response.ok:
        code = response.error.code.value if response.error is not None else "UNKNOWN"
        message = response.error.message if response.error is not None else "Action failed."
        return f"ERROR [{code}]: {message}"

    lines = [_format_header(response)]
    if response.data:
        if response.action == "page.state":
            lines.extend(_format_page_state(response.data))
        elif response.action == "page.dom":
            lines.extend(_format_page_dom(response.data))
        elif response.action == "page.axtree":
            lines.extend(_format_page_axtree(response.data))
        elif response.action == "session.info":
            lines.extend(_format_session_info(response.data))
        elif response.action in _PAGE_INTERACTION_ACTIONS:
            lines.extend(_format_page_interaction(response.data))
        else:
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
