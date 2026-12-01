# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Synchronous, I/O-free snapshot of a browser connection's cached runtime state."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.session_info import TabStatus

if TYPE_CHECKING:
    from collections.abc import Mapping

    from cloakbrowser_use.service.dialog_manager import DialogManager
    from cloakbrowser_use.service.driver.protocols import PageProtocol
    from cloakbrowser_use.service.element_refs import ElementRefRegistry


@dataclass(frozen=True)
class ConnectionSnapshot:
    """Cached connection liveness and per-tab status without any browser round-trips."""

    connected: bool
    active_tab_id: str | None
    tabs: list[TabStatus]


def build_connection_snapshot(
    *,
    connected: bool,
    tabs: Mapping[str, PageProtocol],
    active_tab_id: str | None,
    ref_registry: ElementRefRegistry,
    dialog_manager: DialogManager,
) -> ConnectionSnapshot:
    """Assemble a snapshot from in-memory tab, ref, and dialog bookkeeping."""
    statuses: list[TabStatus] = []
    for index, (tab_id, page) in enumerate(tabs.items()):
        dialogs = dialog_manager.status(tab_id)
        statuses.append(
            TabStatus(
                tab_id=tab_id,
                index=index,
                active=tab_id == active_tab_id,
                url=page.url,
                closed=page.is_closed(),
                ref_count=len(ref_registry.list_refs(tab_id)),
                ref_snapshot_id=ref_registry.active_snapshot_id(tab_id),
                dialog_pending=dialogs["pending"] is not None,
                dialog_armed=dialogs["armed_policy"] is not None,
            )
        )
    return ConnectionSnapshot(connected=connected, active_tab_id=active_tab_id, tabs=statuses)
