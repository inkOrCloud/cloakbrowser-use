# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page state, DOM snapshot, AXTree, and element reference protocol contracts."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFAULT_DOM_MAX_DEPTH = 8
DEFAULT_DOM_MAX_NODES = 400
DEFAULT_DOM_MAX_CHARS = 60_000
DEFAULT_AXTREE_MAX_DEPTH = 12
DEFAULT_AXTREE_MAX_NODES = 500


class DomFormat(str, Enum):
    """Supported output formats for page DOM snapshots."""

    TREE = "tree"
    HTML = "html"
    TEXT = "text"


def _req_str(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string."
    raise InvalidRequestError(msg, details={"field": key})


def _req_nonempty_str(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if isinstance(value, str) and value:
        return value
    msg = f"Field '{key}' must be a non-empty string."
    raise InvalidRequestError(msg, details={"field": key})


def _opt_str(raw: Mapping[str, object], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string or null."
    raise InvalidRequestError(msg, details={"field": key})


def _opt_bool(raw: Mapping[str, object], key: str, *, default: bool) -> bool:
    value = raw.get(key, default)
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean."
    raise InvalidRequestError(msg, details={"field": key})


def _req_bool(raw: Mapping[str, object], key: str) -> bool:
    value = raw.get(key)
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean."
    raise InvalidRequestError(msg, details={"field": key})


def _req_int(raw: Mapping[str, object], key: str) -> int:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"Field '{key}' must be an integer."
        raise InvalidRequestError(msg, details={"field": key})
    return value


def _opt_int(raw: Mapping[str, object], key: str, *, default: int | None) -> int | None:
    value = raw.get(key, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"Field '{key}' must be an integer or null."
        raise InvalidRequestError(msg, details={"field": key})
    return value


def _req_float(raw: Mapping[str, object], key: str) -> float:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"Field '{key}' must be a number."
        raise InvalidRequestError(msg, details={"field": key})
    return float(value)


def _opt_float(raw: Mapping[str, object], key: str, *, default: float) -> float:
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"Field '{key}' must be a number."
        raise InvalidRequestError(msg, details={"field": key})
    return float(value)


def _require_mapping(value: object, field_name: str) -> Mapping[str, object]:
    if not isinstance(value, dict):
        msg = f"Field '{field_name}' must be an object."
        raise InvalidRequestError(msg, details={"field": field_name})
    return value


def _validate_positive_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or value < 1:
        msg = f"Field '{field_name}' must be a positive integer."
        raise InvalidRequestError(msg, details={"field": field_name})


def _validate_optional_nonempty(value: str | None, field_name: str) -> None:
    if value is not None and (not isinstance(value, str) or not value):
        msg = f"Field '{field_name}' must be a non-empty string or null."
        raise InvalidRequestError(msg, details={"field": field_name})


@dataclass(frozen=True)
class ViewportState:
    """Observable viewport dimensions and scaling metrics."""

    width: int
    height: int
    device_pixel_ratio: float = 1.0
    scale: float = 1.0

    def to_dict(self) -> dict[str, object]:
        """Serialize viewport state to a JSON-compatible dictionary."""
        return {
            "width": self.width,
            "height": self.height,
            "device_pixel_ratio": self.device_pixel_ratio,
            "scale": self.scale,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ViewportState:
        """Deserialize a ViewportState from a mapping."""
        return cls(
            width=_req_int(raw, "width"),
            height=_req_int(raw, "height"),
            device_pixel_ratio=_opt_float(raw, "device_pixel_ratio", default=1.0),
            scale=_opt_float(raw, "scale", default=1.0),
        )


@dataclass(frozen=True)
class ScrollState:
    """Observable page scroll offsets and boundary flags."""

    x: float
    y: float
    scroll_width: float
    scroll_height: float
    max_x: float
    max_y: float
    at_top: bool
    at_bottom: bool

    def to_dict(self) -> dict[str, object]:
        """Serialize scroll state to a JSON-compatible dictionary."""
        return {
            "x": self.x,
            "y": self.y,
            "scroll_width": self.scroll_width,
            "scroll_height": self.scroll_height,
            "max_x": self.max_x,
            "max_y": self.max_y,
            "at_top": self.at_top,
            "at_bottom": self.at_bottom,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ScrollState:
        """Deserialize a ScrollState from a mapping."""
        return cls(
            x=_req_float(raw, "x"),
            y=_req_float(raw, "y"),
            scroll_width=_req_float(raw, "scroll_width"),
            scroll_height=_req_float(raw, "scroll_height"),
            max_x=_req_float(raw, "max_x"),
            max_y=_req_float(raw, "max_y"),
            at_top=_req_bool(raw, "at_top"),
            at_bottom=_req_bool(raw, "at_bottom"),
        )


@dataclass(frozen=True)
class FrameInfo:
    """Metadata describing a frame in the active page frame tree."""

    frame_id: str
    url: str
    name: str = ""
    parent_frame_id: str | None = None
    is_main: bool = False

    def to_dict(self) -> dict[str, object]:
        """Serialize frame info to a JSON-compatible dictionary."""
        return {
            "frame_id": self.frame_id,
            "url": self.url,
            "name": self.name,
            "parent_frame_id": self.parent_frame_id,
            "is_main": self.is_main,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> FrameInfo:
        """Deserialize a FrameInfo from a mapping."""
        return cls(
            frame_id=_req_nonempty_str(raw, "frame_id"),
            url=_req_str(raw, "url"),
            name=_opt_str(raw, "name") or "",
            parent_frame_id=_opt_str(raw, "parent_frame_id"),
            is_main=_opt_bool(raw, "is_main", default=False),
        )


@dataclass(frozen=True)
class ActiveElementInfo:
    """Summary of the currently focused element in the active document."""

    tag: str
    element_id: str | None = None
    name: str | None = None
    role: str | None = None
    input_type: str | None = None
    is_editable: bool = False
    text: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize active element info to a JSON-compatible dictionary."""
        return {
            "tag": self.tag,
            "id": self.element_id,
            "name": self.name,
            "role": self.role,
            "type": self.input_type,
            "is_editable": self.is_editable,
            "text": self.text,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ActiveElementInfo:
        """Deserialize an ActiveElementInfo from a mapping."""
        return cls(
            tag=_req_nonempty_str(raw, "tag"),
            element_id=_opt_str(raw, "id"),
            name=_opt_str(raw, "name"),
            role=_opt_str(raw, "role"),
            input_type=_opt_str(raw, "type"),
            is_editable=_opt_bool(raw, "is_editable", default=False),
            text=_opt_str(raw, "text"),
        )


@dataclass(frozen=True)
class PageState:
    """Comprehensive observable runtime state of the active browser page."""

    tab_id: str
    url: str
    title: str
    ready_state: str
    visibility_state: str
    has_focus: bool
    lang: str
    charset: str
    viewport: ViewportState
    scroll: ScrollState
    frames: tuple[FrameInfo, ...] = ()
    active_element: ActiveElementInfo | None = None
    browser_id: str = ""
    connection_id: str = ""

    def to_dict(self) -> dict[str, object]:
        """Serialize page state to a JSON-compatible dictionary."""
        return {
            "tab_id": self.tab_id,
            "url": self.url,
            "title": self.title,
            "ready_state": self.ready_state,
            "visibility_state": self.visibility_state,
            "has_focus": self.has_focus,
            "lang": self.lang,
            "charset": self.charset,
            "viewport": self.viewport.to_dict(),
            "scroll": self.scroll.to_dict(),
            "frames": [frame.to_dict() for frame in self.frames],
            "active_element": (
                self.active_element.to_dict() if self.active_element is not None else None
            ),
            "browser_id": self.browser_id,
            "connection_id": self.connection_id,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> PageState:
        """Deserialize a PageState from a mapping."""
        viewport_raw = _require_mapping(raw.get("viewport"), "viewport")
        scroll_raw = _require_mapping(raw.get("scroll"), "scroll")
        frames_raw = raw.get("frames", [])
        if not isinstance(frames_raw, list):
            msg = "Field 'frames' must be a list."
            raise InvalidRequestError(msg, details={"field": "frames"})
        frames = tuple(
            FrameInfo.from_dict(_require_mapping(item, "frames[]")) for item in frames_raw
        )
        active_raw = raw.get("active_element")
        active_element = (
            ActiveElementInfo.from_dict(_require_mapping(active_raw, "active_element"))
            if active_raw is not None
            else None
        )
        return cls(
            tab_id=_req_nonempty_str(raw, "tab_id"),
            url=_req_str(raw, "url"),
            title=_req_str(raw, "title"),
            ready_state=_req_str(raw, "ready_state"),
            visibility_state=_req_str(raw, "visibility_state"),
            has_focus=_req_bool(raw, "has_focus"),
            lang=_req_str(raw, "lang"),
            charset=_req_str(raw, "charset"),
            viewport=ViewportState.from_dict(viewport_raw),
            scroll=ScrollState.from_dict(scroll_raw),
            frames=frames,
            active_element=active_element,
            browser_id=_opt_str(raw, "browser_id") or "",
            connection_id=_opt_str(raw, "connection_id") or "",
        )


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
