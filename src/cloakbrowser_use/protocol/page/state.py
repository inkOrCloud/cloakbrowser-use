# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page state contracts: viewport, scroll, frame, active element, page state."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.page._validation import (
    _opt_bool,
    _opt_float,
    _opt_str,
    _req_bool,
    _req_float,
    _req_int,
    _req_nonempty_str,
    _req_str,
    _require_mapping,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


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
