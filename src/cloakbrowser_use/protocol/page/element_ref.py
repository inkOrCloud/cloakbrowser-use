# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Element reference entry contract."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.page._validation import (
    _opt_str,
    _req_int,
    _req_nonempty_str,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class ElementRefEntry:
    """Mapping between an agent element ref (e.g. e1) and its CDP backend node."""

    ref: str
    backend_node_id: int
    tab_id: str
    snapshot_id: str
    source: str
    role: str | None = None
    tag: str | None = None
    name: str | None = None
    frame_id: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize element ref entry to a JSON-compatible dictionary."""
        return {
            "ref": self.ref,
            "backend_node_id": self.backend_node_id,
            "tab_id": self.tab_id,
            "snapshot_id": self.snapshot_id,
            "source": self.source,
            "role": self.role,
            "tag": self.tag,
            "name": self.name,
            "frame_id": self.frame_id,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ElementRefEntry:
        """Deserialize an ElementRefEntry from a mapping."""
        return cls(
            ref=_req_nonempty_str(raw, "ref"),
            backend_node_id=_req_int(raw, "backend_node_id"),
            tab_id=_req_nonempty_str(raw, "tab_id"),
            snapshot_id=_req_nonempty_str(raw, "snapshot_id"),
            source=_req_nonempty_str(raw, "source"),
            role=_opt_str(raw, "role"),
            tag=_opt_str(raw, "tag"),
            name=_opt_str(raw, "name"),
            frame_id=_opt_str(raw, "frame_id"),
        )
