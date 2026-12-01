# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""DOM snapshot and AXTree option contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.page._validation import (
    _opt_bool,
    _opt_int,
    _opt_str,
    _validate_optional_nonempty,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.page.constants import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    DomFormat,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass
class DomSnapshotOptions:
    """Validated options controlling `page.dom` capture and compaction."""

    output_format: DomFormat = DomFormat.TREE
    selector: str | None = None
    max_depth: int | None = DEFAULT_DOM_MAX_DEPTH
    max_nodes: int = DEFAULT_DOM_MAX_NODES
    max_chars: int = DEFAULT_DOM_MAX_CHARS
    pierce_shadow: bool = True
    include_attributes: bool = True
    assign_refs: bool = True

    def __post_init__(self) -> None:
        """Normalize DomFormat and validate bounds."""
        if not isinstance(self.output_format, DomFormat):
            try:
                self.output_format = DomFormat(self.output_format)
            except ValueError as exc:
                msg = f"Unsupported DOM format: {self.output_format}"
                raise InvalidRequestError(msg, details={"field": "format"}) from exc
        self.validate()

    def validate(self) -> None:
        """Validate numeric limits and selector syntax constraints."""
        _validate_optional_nonempty(self.selector, "selector")
        if self.max_depth is not None:
            _validate_positive_int(self.max_depth, "max_depth")
        _validate_positive_int(self.max_nodes, "max_nodes")
        _validate_positive_int(self.max_chars, "max_chars")

    def to_dict(self) -> dict[str, object]:
        """Serialize DOM snapshot options to a JSON-compatible dictionary."""
        return {
            "format": self.output_format.value,
            "selector": self.selector,
            "max_depth": self.max_depth,
            "max_nodes": self.max_nodes,
            "max_chars": self.max_chars,
            "pierce_shadow": self.pierce_shadow,
            "include_attributes": self.include_attributes,
            "assign_refs": self.assign_refs,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> DomSnapshotOptions:
        """Deserialize and validate DomSnapshotOptions from a mapping."""
        raw_format = raw.get("format", DomFormat.TREE.value)
        if isinstance(raw_format, DomFormat):
            output_format = raw_format
        elif isinstance(raw_format, str):
            try:
                output_format = DomFormat(raw_format)
            except ValueError as exc:
                msg = f"Unsupported DOM format: {raw_format}"
                raise InvalidRequestError(msg, details={"field": "format"}) from exc
        else:
            msg = "Field 'format' must be a valid format string."
            raise InvalidRequestError(msg, details={"field": "format"})

        max_nodes = _opt_int(raw, "max_nodes", default=DEFAULT_DOM_MAX_NODES)
        max_chars = _opt_int(raw, "max_chars", default=DEFAULT_DOM_MAX_CHARS)
        return cls(
            output_format=output_format,
            selector=_opt_str(raw, "selector"),
            max_depth=_opt_int(raw, "max_depth", default=DEFAULT_DOM_MAX_DEPTH),
            max_nodes=max_nodes if max_nodes is not None else DEFAULT_DOM_MAX_NODES,
            max_chars=max_chars if max_chars is not None else DEFAULT_DOM_MAX_CHARS,
            pierce_shadow=_opt_bool(raw, "pierce_shadow", default=True),
            include_attributes=_opt_bool(raw, "include_attributes", default=True),
            assign_refs=_opt_bool(raw, "assign_refs", default=True),
        )


@dataclass
class AxTreeOptions:
    """Validated options controlling `page.axtree` capture and compaction."""

    compact: bool = True
    interactive_only: bool = False
    max_depth: int | None = DEFAULT_AXTREE_MAX_DEPTH
    max_nodes: int = DEFAULT_AXTREE_MAX_NODES
    frame_id: str | None = None
    raw: bool = False
    assign_refs: bool = True

    def __post_init__(self) -> None:
        """Validate option bounds."""
        self.validate()

    def validate(self) -> None:
        """Validate numeric limits and frame identifier constraints."""
        _validate_optional_nonempty(self.frame_id, "frame_id")
        if self.max_depth is not None:
            _validate_positive_int(self.max_depth, "max_depth")
        _validate_positive_int(self.max_nodes, "max_nodes")

    def to_dict(self) -> dict[str, object]:
        """Serialize AXTree options to a JSON-compatible dictionary."""
        return {
            "compact": self.compact,
            "interactive_only": self.interactive_only,
            "max_depth": self.max_depth,
            "max_nodes": self.max_nodes,
            "frame_id": self.frame_id,
            "raw": self.raw,
            "assign_refs": self.assign_refs,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> AxTreeOptions:
        """Deserialize and validate AxTreeOptions from a mapping."""
        max_nodes = _opt_int(raw, "max_nodes", default=DEFAULT_AXTREE_MAX_NODES)
        return cls(
            compact=_opt_bool(raw, "compact", default=True),
            interactive_only=_opt_bool(raw, "interactive_only", default=False),
            max_depth=_opt_int(raw, "max_depth", default=DEFAULT_AXTREE_MAX_DEPTH),
            max_nodes=max_nodes if max_nodes is not None else DEFAULT_AXTREE_MAX_NODES,
            frame_id=_opt_str(raw, "frame_id"),
            raw=_opt_bool(raw, "raw", default=False),
            assign_refs=_opt_bool(raw, "assign_refs", default=True),
        )
