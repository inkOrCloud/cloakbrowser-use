# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Text rendering for ``session.info`` runtime status."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.session_info import SessionInfo

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.session_info import TabStatus

_MS_PER_SECOND = 1000
_SECONDS_PER_MINUTE = 60
_MINUTES_PER_HOUR = 60


def _format_duration(milliseconds: int) -> str:
    seconds = milliseconds / _MS_PER_SECOND
    if seconds < _SECONDS_PER_MINUTE:
        return f"{seconds:.1f}s"
    total_seconds = int(seconds)
    minutes, secs = divmod(total_seconds, _SECONDS_PER_MINUTE)
    hours, minutes = divmod(minutes, _MINUTES_PER_HOUR)
    if hours:
        return f"{hours}h{minutes:02d}m{secs:02d}s"
    return f"{minutes}m{secs:02d}s"


def _format_tab(tab: TabStatus) -> str:
    marker = "*" if tab.active else " "
    snapshot = f" ({tab.ref_snapshot_id})" if tab.ref_snapshot_id is not None else ""
    flags = []
    if tab.dialog_pending:
        flags.append("dialog-pending")
    if tab.dialog_armed:
        flags.append("dialog-armed")
    if tab.closed:
        flags.append("closed")
    suffix = f" [{', '.join(flags)}]" if flags else ""
    return f"  {marker} {tab.tab_id}  {tab.url}  refs={tab.ref_count}{snapshot}{suffix}"


def _format_session_info(data: dict[str, object]) -> list[str]:
    try:
        info = SessionInfo.from_dict(data)
    except InvalidRequestError:
        return [json.dumps(data, ensure_ascii=False, indent=2)]

    summary = info.summary
    connected = "yes" if info.connected else "no"
    lines = [
        f"state: {info.state.value}   mode: {summary.mode.value}   connected: {connected}",
        (
            f"uptime: {_format_duration(info.uptime_ms)}   "
            f"idle: {_format_duration(info.idle_ms)}   ops: {summary.operation_count}"
        ),
    ]
    cdp_url = info.config.get("cdp_url")
    if isinstance(cdp_url, str):
        lines.append(f"cdp_url: {cdp_url}")
    if summary.active_tab_id is not None:
        title = json.dumps(summary.active_title or "", ensure_ascii=False)
        lines.append(f"active: {summary.active_tab_id}  {summary.active_url or ''}  {title}")
    lines.append(f"tabs: {info.tab_count}")
    if info.tabs is not None:
        lines.extend(_format_tab(tab) for tab in info.tabs)
    return lines
