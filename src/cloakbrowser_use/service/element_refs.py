# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tab-scoped element reference registry mapping agent refs to CDP backend nodes."""

from __future__ import annotations

from dataclasses import dataclass

from cloakbrowser_use.protocol.errors import ElementNotFoundError
from cloakbrowser_use.protocol.page import ElementRefEntry


@dataclass(frozen=True)
class ElementRefSpec:
    """Descriptor used to register a new element reference inside a snapshot."""

    backend_node_id: int
    source: str
    role: str | None = None
    tag: str | None = None
    name: str | None = None
    frame_id: str | None = None


class ElementRefRegistry:
    """Per-session, tab-scoped registry mapping short refs (e1, e2, ...) to CDP nodes."""

    def __init__(self) -> None:
        """Initialize an empty element reference registry."""
        self._snapshot_seq = 0
        self._active_snapshot: dict[str, str] = {}
        self._entries_by_tab: dict[str, dict[str, ElementRefEntry]] = {}
        self._ref_counters: dict[str, int] = {}

    def begin_snapshot(self, tab_id: str) -> str:
        """Start a new snapshot for tab_id, replacing any prior refs for that tab."""
        self._snapshot_seq += 1
        snapshot_id = f"snap_{self._snapshot_seq}"
        self._active_snapshot[tab_id] = snapshot_id
        self._entries_by_tab[tab_id] = {}
        self._ref_counters[tab_id] = 0
        return snapshot_id

    def register(
        self,
        tab_id: str,
        snapshot_id: str,
        spec: ElementRefSpec,
    ) -> ElementRefEntry:
        """Register a node in tab_id's current snapshot and return its assigned ref entry."""
        if self._active_snapshot.get(tab_id) != snapshot_id:
            self._active_snapshot[tab_id] = snapshot_id
            self._entries_by_tab[tab_id] = {}
            self._ref_counters[tab_id] = 0

        next_index = self._ref_counters.get(tab_id, 0) + 1
        self._ref_counters[tab_id] = next_index
        ref = f"e{next_index}"
        entry = ElementRefEntry(
            ref=ref,
            backend_node_id=spec.backend_node_id,
            tab_id=tab_id,
            snapshot_id=snapshot_id,
            source=spec.source,
            role=spec.role,
            tag=spec.tag,
            name=spec.name,
            frame_id=spec.frame_id,
        )
        self._entries_by_tab[tab_id][ref] = entry
        return entry

    def resolve(self, tab_id: str, ref: str) -> ElementRefEntry:
        """Resolve an element ref (accepting 'e1' or '@e1') for tab_id."""
        normalized = ref.removeprefix("@")
        tab_entries = self._entries_by_tab.get(tab_id)
        entry = tab_entries.get(normalized) if tab_entries is not None else None
        if entry is None:
            details: dict[str, object] = {"tab_id": tab_id}
            snapshot_id = self._active_snapshot.get(tab_id)
            if snapshot_id is not None:
                details["snapshot_id"] = snapshot_id
            raise ElementNotFoundError(ref, details=details)
        return entry

    def list_refs(self, tab_id: str) -> list[ElementRefEntry]:
        """Return all registered ref entries for tab_id in registration order."""
        tab_entries = self._entries_by_tab.get(tab_id)
        if tab_entries is None:
            return []
        return list(tab_entries.values())

    def active_snapshot_id(self, tab_id: str) -> str | None:
        """Return the latest snapshot ID recorded for tab_id, if any."""
        return self._active_snapshot.get(tab_id)

    def clear_tab(self, tab_id: str) -> None:
        """Invalidate all element refs belonging to tab_id."""
        self._active_snapshot.pop(tab_id, None)
        self._entries_by_tab.pop(tab_id, None)
        self._ref_counters.pop(tab_id, None)

    def clear_all(self) -> None:
        """Invalidate all element refs across all tabs."""
        self._active_snapshot.clear()
        self._entries_by_tab.clear()
        self._ref_counters.clear()
