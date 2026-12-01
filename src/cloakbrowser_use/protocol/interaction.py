# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page interaction target and action option protocol contracts."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFAULT_INTERACTION_TIMEOUT_MS = 10_000
DEFAULT_SCROLL_AMOUNT = 600
MAX_CLICK_COUNT = 3
MIN_JPEG_QUALITY = 0
MAX_JPEG_QUALITY = 100
DEFAULT_DRAG_STEPS = 12
MAX_DRAG_STEPS = 100
VALID_MODIFIERS = frozenset({"Alt", "Control", "Meta", "Shift", "ControlOrMeta"})
_CLI_REF_RE = re.compile(r"^@?e\d+$")


class MouseButton(str, Enum):
    """Supported mouse buttons for click interactions."""

    LEFT = "left"
    RIGHT = "right"
    MIDDLE = "middle"


class ScrollDirection(str, Enum):
    """Supported directional scroll axes."""

    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class WaitState(str, Enum):
    """Supported DOM element states for selector waits."""

    VISIBLE = "visible"
    ATTACHED = "attached"
    HIDDEN = "hidden"
    DETACHED = "detached"


class LoadState(str, Enum):
    """Supported page load states for navigation/load waits."""

    LOAD = "load"
    DOMCONTENTLOADED = "domcontentloaded"
    NETWORKIDLE = "networkidle"


class ScreenshotFormat(str, Enum):
    """Supported image encodings for page screenshots."""

    PNG = "png"
    JPEG = "jpeg"


class DialogAction(str, Enum):
    """Supported JavaScript dialog management actions."""

    STATUS = "status"
    ACCEPT = "accept"
    DISMISS = "dismiss"
    CLEAR = "clear"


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


def _opt_int(raw: Mapping[str, object], key: str, *, default: int | None) -> int | None:
    value = raw.get(key, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"Field '{key}' must be an integer or null."
        raise InvalidRequestError(msg, details={"field": key})
    return value


def _opt_float(raw: Mapping[str, object], key: str) -> float | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"Field '{key}' must be a number or null."
        raise InvalidRequestError(msg, details={"field": key})
    return float(value)


def _validate_positive_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or value < 1:
        msg = f"Field '{field_name}' must be a positive integer."
        raise InvalidRequestError(msg, details={"field": field_name})


def _validate_nonnegative_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or value < 0:
        msg = f"Field '{field_name}' must be a non-negative integer."
        raise InvalidRequestError(msg, details={"field": field_name})


def _validate_optional_nonempty(value: str | None, field_name: str) -> None:
    if value is not None and (not isinstance(value, str) or not value):
        msg = f"Field '{field_name}' must be a non-empty string or null."
        raise InvalidRequestError(msg, details={"field": field_name})


def _coerce_enum(value: object, enum_cls: type[Enum], field_name: str) -> Enum:
    if isinstance(value, enum_cls):
        return value
    if isinstance(value, str):
        try:
            return enum_cls(value)
        except ValueError as exc:
            msg = f"Unsupported {field_name}: {value}"
            raise InvalidRequestError(msg, details={"field": field_name}) from exc
    msg = f"Field '{field_name}' must be a valid string."
    raise InvalidRequestError(msg, details={"field": field_name})


def _extract_str_items(
    raw: Mapping[str, object],
    plural_key: str,
    singular_key: str,
) -> tuple[str, ...]:
    items: list[str] = []
    plural = raw.get(plural_key)
    if plural is not None:
        if isinstance(plural, str):
            items.append(plural)
        elif isinstance(plural, (list, tuple)) and all(isinstance(v, str) for v in plural):
            items.extend(plural)
        else:
            msg = f"Field '{plural_key}' must be a string or list of strings."
            raise InvalidRequestError(msg, details={"field": plural_key})

    singular = raw.get(singular_key)
    if singular is not None:
        if not isinstance(singular, str):
            msg = f"Field '{singular_key}' must be a string."
            raise InvalidRequestError(msg, details={"field": singular_key})
        items.append(singular)
    return tuple(items)


def _extract_int_items(
    raw: Mapping[str, object],
    plural_key: str,
    singular_key: str,
) -> tuple[int, ...]:
    items: list[int] = []
    plural = raw.get(plural_key)
    if plural is not None:
        if isinstance(plural, (list, tuple)) and all(
            isinstance(v, int) and not isinstance(v, bool) for v in plural
        ):
            items.extend(plural)
        elif isinstance(plural, int) and not isinstance(plural, bool):
            items.append(plural)
        else:
            msg = f"Field '{plural_key}' must be an integer or list of integers."
            raise InvalidRequestError(msg, details={"field": plural_key})

    singular = raw.get(singular_key)
    if singular is not None:
        if isinstance(singular, bool) or not isinstance(singular, int):
            msg = f"Field '{singular_key}' must be an integer."
            raise InvalidRequestError(msg, details={"field": singular_key})
        items.append(singular)
    return tuple(items)


@dataclass(frozen=True)
class ElementTarget:
    """Unified element or coordinate target for page interaction actions."""

    ref: str | None = None
    selector: str | None = None
    x: float | None = None
    y: float | None = None

    def __post_init__(self) -> None:
        """Validate mutual exclusivity and coordinate completeness."""
        _validate_optional_nonempty(self.ref, "ref")
        _validate_optional_nonempty(self.selector, "selector")
        if (self.x is None) != (self.y is None):
            msg = "Both 'x' and 'y' must be provided together."
            raise InvalidRequestError(msg, details={"field": "x"})
        if self.x is not None and isinstance(self.x, bool):
            msg = "Field 'x' must be a number."
            raise InvalidRequestError(msg, details={"field": "x"})
        if self.y is not None and isinstance(self.y, bool):
            msg = "Field 'y' must be a number."
            raise InvalidRequestError(msg, details={"field": "y"})

        mode_count = sum(
            [
                self.ref is not None,
                self.selector is not None,
                self.x is not None,
            ]
        )
        if mode_count > 1:
            msg = "Specify at most one targeting mode: 'ref', 'selector', or ('x', 'y')."
            raise InvalidRequestError(msg, details={"field": "target"})

    @property
    def is_empty(self) -> bool:
        """Return whether no target mode is configured."""
        return self.ref is None and self.selector is None and self.x is None

    @property
    def has_coordinates(self) -> bool:
        """Return whether this target addresses viewport coordinates."""
        return self.x is not None and self.y is not None

    @property
    def label(self) -> str:
        """Return a concise human-readable label for errors and metadata."""
        if self.ref is not None:
            return self.ref
        if self.selector is not None:
            return self.selector
        if self.x is not None and self.y is not None:
            return f"({self.x}, {self.y})"
        return "<empty>"

    def require_target(self, *, allow_coordinates: bool = True) -> None:
        """Ensure this target specifies a valid addressable node or coordinate."""
        if self.is_empty:
            msg = "An element target ('ref' or 'selector') is required."
            raise InvalidRequestError(msg, details={"field": "target"})
        if self.has_coordinates and not allow_coordinates:
            msg = "This action requires 'ref' or 'selector'; coordinates are not supported."
            raise InvalidRequestError(msg, details={"field": "target"})

    @classmethod
    def parse_cli_target(cls, raw: str) -> ElementTarget:
        """Parse a CLI positional target as a ref (e1/@e1) or CSS selector."""
        if not raw:
            msg = "Target must be a non-empty ref or selector."
            raise InvalidRequestError(msg, details={"field": "target"})
        if _CLI_REF_RE.fullmatch(raw):
            return cls(ref=raw)
        return cls(selector=raw)

    def to_dict(self) -> dict[str, object]:
        """Serialize non-null target fields to a JSON-compatible dictionary."""
        payload: dict[str, object] = {}
        if self.ref is not None:
            payload["ref"] = self.ref
        if self.selector is not None:
            payload["selector"] = self.selector
        if self.x is not None:
            payload["x"] = self.x
        if self.y is not None:
            payload["y"] = self.y
        return payload

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ElementTarget:
        """Parse an ElementTarget from nested 'target' or flat parent mapping keys."""
        nested = raw.get("target")
        if nested is not None:
            if not isinstance(nested, dict):
                msg = "Field 'target' must be an object."
                raise InvalidRequestError(msg, details={"field": "target"})
            return cls(
                ref=_opt_str(nested, "ref"),
                selector=_opt_str(nested, "selector"),
                x=_opt_float(nested, "x"),
                y=_opt_float(nested, "y"),
            )
        return cls(
            ref=_opt_str(raw, "ref"),
            selector=_opt_str(raw, "selector"),
            x=_opt_float(raw, "x"),
            y=_opt_float(raw, "y"),
        )


def _optional_target_from_dict(raw: Mapping[str, object]) -> ElementTarget | None:
    target = ElementTarget.from_dict(raw)
    return None if target.is_empty else target


@dataclass
class ClickOptions:
    """Validated options for `page.click`."""

    target: ElementTarget
    button: MouseButton = MouseButton.LEFT
    click_count: int = 1
    modifiers: tuple[str, ...] = ()
    force: bool = False
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize enums/tuples and validate click options."""
        if not isinstance(self.button, MouseButton):
            self.button = MouseButton(_coerce_enum(self.button, MouseButton, "button"))
        self.modifiers = tuple(self.modifiers)
        self.validate()

    def validate(self) -> None:
        """Validate target, click count, modifier keys, and timeout."""
        self.target.require_target(allow_coordinates=True)
        if (
            isinstance(self.click_count, bool)
            or self.click_count < 1
            or self.click_count > MAX_CLICK_COUNT
        ):
            msg = f"Field 'click_count' must be between 1 and {MAX_CLICK_COUNT}."
            raise InvalidRequestError(msg, details={"field": "click_count"})
        for modifier in self.modifiers:
            if modifier not in VALID_MODIFIERS:
                msg = f"Unsupported modifier key: {modifier}"
                raise InvalidRequestError(msg, details={"field": "modifiers"})
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize ClickOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict(),
            "button": self.button.value,
            "click_count": self.click_count,
            "modifiers": list(self.modifiers),
            "force": self.force,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ClickOptions:
        """Deserialize and validate ClickOptions from a mapping."""
        raw_mods = raw.get("modifiers", [])
        if not isinstance(raw_mods, (list, tuple)) or not all(isinstance(m, str) for m in raw_mods):
            msg = "Field 'modifiers' must be a list of strings."
            raise InvalidRequestError(msg, details={"field": "modifiers"})
        button = MouseButton(
            _coerce_enum(raw.get("button", MouseButton.LEFT.value), MouseButton, "button")
        )
        click_count = _opt_int(raw, "click_count", default=1)
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            target=ElementTarget.from_dict(raw),
            button=button,
            click_count=click_count if click_count is not None else 1,
            modifiers=tuple(raw_mods),
            force=_opt_bool(raw, "force", default=False),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class HoverOptions:
    """Validated options for `page.hover`."""

    target: ElementTarget
    force: bool = False
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Validate hover options."""
        self.validate()

    def validate(self) -> None:
        """Validate target and timeout."""
        self.target.require_target(allow_coordinates=True)
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize HoverOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict(),
            "force": self.force,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> HoverOptions:
        """Deserialize and validate HoverOptions from a mapping."""
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            target=ElementTarget.from_dict(raw),
            force=_opt_bool(raw, "force", default=False),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class ScrollOptions:
    """Validated options for `page.scroll`."""

    target: ElementTarget | None = None
    direction: ScrollDirection | None = None
    amount: int = DEFAULT_SCROLL_AMOUNT
    delta_x: float | None = None
    delta_y: float | None = None
    to_top: bool = False
    to_bottom: bool = False

    def __post_init__(self) -> None:
        """Normalize defaults and validate scroll options."""
        if self.target is not None and self.target.is_empty:
            self.target = None
        if self.direction is not None and not isinstance(self.direction, ScrollDirection):
            self.direction = ScrollDirection(
                _coerce_enum(self.direction, ScrollDirection, "direction")
            )
        if (
            self.target is None
            and self.direction is None
            and self.delta_x is None
            and self.delta_y is None
            and not self.to_top
            and not self.to_bottom
        ):
            self.direction = ScrollDirection.DOWN
        self.validate()

    def validate(self) -> None:
        """Validate scroll boundary flags, deltas, and target compatibility."""
        if self.to_top and self.to_bottom:
            msg = "Cannot specify both 'to_top' and 'to_bottom'."
            raise InvalidRequestError(msg, details={"field": "to_top"})
        _validate_positive_int(self.amount, "amount")
        if self.delta_x is not None and isinstance(self.delta_x, bool):
            msg = "Field 'delta_x' must be a number or null."
            raise InvalidRequestError(msg, details={"field": "delta_x"})
        if self.delta_y is not None and isinstance(self.delta_y, bool):
            msg = "Field 'delta_y' must be a number or null."
            raise InvalidRequestError(msg, details={"field": "delta_y"})
        if (
            self.target is not None
            and self.target.has_coordinates
            and self.direction is None
            and self.delta_x is None
            and self.delta_y is None
            and not self.to_top
            and not self.to_bottom
        ):
            msg = "Coordinate scroll target requires 'direction' or 'delta_x'/'delta_y'."
            raise InvalidRequestError(msg, details={"field": "direction"})

    def to_dict(self) -> dict[str, object]:
        """Serialize ScrollOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict() if self.target is not None else None,
            "direction": self.direction.value if self.direction is not None else None,
            "amount": self.amount,
            "delta_x": self.delta_x,
            "delta_y": self.delta_y,
            "to_top": self.to_top,
            "to_bottom": self.to_bottom,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ScrollOptions:
        """Deserialize and validate ScrollOptions from a mapping."""
        raw_dir = raw.get("direction")
        direction = (
            ScrollDirection(_coerce_enum(raw_dir, ScrollDirection, "direction"))
            if raw_dir is not None
            else None
        )
        amount = _opt_int(raw, "amount", default=DEFAULT_SCROLL_AMOUNT)
        return cls(
            target=_optional_target_from_dict(raw),
            direction=direction,
            amount=amount if amount is not None else DEFAULT_SCROLL_AMOUNT,
            delta_x=_opt_float(raw, "delta_x"),
            delta_y=_opt_float(raw, "delta_y"),
            to_top=_opt_bool(raw, "to_top", default=False),
            to_bottom=_opt_bool(raw, "to_bottom", default=False),
        )


@dataclass
class FillOptions:
    """Validated options for `page.fill`."""

    target: ElementTarget
    text: str
    clear: bool = True
    submit: bool = False
    force: bool = False
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Validate fill options."""
        self.validate()

    def validate(self) -> None:
        """Validate element target, text payload, and timeout."""
        self.target.require_target(allow_coordinates=False)
        if not isinstance(self.text, str):
            msg = "Field 'text' must be a string."
            raise InvalidRequestError(msg, details={"field": "text"})
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize FillOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict(),
            "text": self.text,
            "clear": self.clear,
            "submit": self.submit,
            "force": self.force,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> FillOptions:
        """Deserialize and validate FillOptions from a mapping."""
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            target=ElementTarget.from_dict(raw),
            text=_req_str(raw, "text"),
            clear=_opt_bool(raw, "clear", default=True),
            submit=_opt_bool(raw, "submit", default=False),
            force=_opt_bool(raw, "force", default=False),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class TypeOptions:
    """Validated options for `page.type`."""

    text: str
    target: ElementTarget | None = None
    clear: bool = False
    submit: bool = False
    delay_ms: int | None = None
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize target and validate type options."""
        if self.target is not None and self.target.is_empty:
            self.target = None
        self.validate()

    def validate(self) -> None:
        """Validate optional target, text, delay, and timeout."""
        if self.target is not None:
            self.target.require_target(allow_coordinates=False)
        if not isinstance(self.text, str):
            msg = "Field 'text' must be a string."
            raise InvalidRequestError(msg, details={"field": "text"})
        if self.delay_ms is not None:
            _validate_nonnegative_int(self.delay_ms, "delay_ms")
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize TypeOptions to a JSON-compatible dictionary."""
        return {
            "text": self.text,
            "target": self.target.to_dict() if self.target is not None else None,
            "clear": self.clear,
            "submit": self.submit,
            "delay_ms": self.delay_ms,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> TypeOptions:
        """Deserialize and validate TypeOptions from a mapping."""
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            text=_req_str(raw, "text"),
            target=_optional_target_from_dict(raw),
            clear=_opt_bool(raw, "clear", default=False),
            submit=_opt_bool(raw, "submit", default=False),
            delay_ms=_opt_int(raw, "delay_ms", default=None),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class PressOptions:
    """Validated options for `page.press`."""

    key: str
    target: ElementTarget | None = None
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize target and validate key press options."""
        if self.target is not None and self.target.is_empty:
            self.target = None
        self.validate()

    def validate(self) -> None:
        """Validate key name, optional target, and timeout."""
        if not isinstance(self.key, str) or not self.key:
            msg = "Field 'key' must be a non-empty string."
            raise InvalidRequestError(msg, details={"field": "key"})
        if self.target is not None:
            self.target.require_target(allow_coordinates=False)
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize PressOptions to a JSON-compatible dictionary."""
        return {
            "key": self.key,
            "target": self.target.to_dict() if self.target is not None else None,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> PressOptions:
        """Deserialize and validate PressOptions from a mapping."""
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            key=_req_nonempty_str(raw, "key"),
            target=_optional_target_from_dict(raw),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class SelectOptions:
    """Validated options for `page.select`."""

    target: ElementTarget
    values: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    indexes: tuple[int, ...] = ()
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize tuple fields and validate select options."""
        self.values = tuple(self.values)
        self.labels = tuple(self.labels)
        self.indexes = tuple(self.indexes)
        self.validate()

    def validate(self) -> None:
        """Validate target, selection criteria, and timeout."""
        self.target.require_target(allow_coordinates=False)
        if not (self.values or self.labels or self.indexes):
            msg = "At least one of 'values', 'labels', or 'indexes' must be specified."
            raise InvalidRequestError(msg, details={"field": "values"})
        for idx in self.indexes:
            _validate_nonnegative_int(idx, "indexes")
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize SelectOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict(),
            "values": list(self.values),
            "labels": list(self.labels),
            "indexes": list(self.indexes),
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> SelectOptions:
        """Deserialize and validate SelectOptions from a mapping."""
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            target=ElementTarget.from_dict(raw),
            values=_extract_str_items(raw, "values", "value"),
            labels=_extract_str_items(raw, "labels", "label"),
            indexes=_extract_int_items(raw, "indexes", "index"),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class CheckOptions:
    """Validated options for `page.check` and `page.uncheck`."""

    target: ElementTarget
    checked: bool = True
    force: bool = False
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Validate check/uncheck options."""
        self.validate()

    def validate(self) -> None:
        """Validate target and timeout."""
        self.target.require_target(allow_coordinates=False)
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize CheckOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict(),
            "checked": self.checked,
            "force": self.force,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> CheckOptions:
        """Deserialize and validate CheckOptions from a mapping."""
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            target=ElementTarget.from_dict(raw),
            checked=_opt_bool(raw, "checked", default=True),
            force=_opt_bool(raw, "force", default=False),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class WaitOptions:
    """Validated options for `page.wait`."""

    duration_ms: int | None = None
    selector: str | None = None
    state: WaitState = WaitState.VISIBLE
    text: str | None = None
    url: str | None = None
    load_state: LoadState | None = None
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize enums and validate wait options."""
        if not isinstance(self.state, WaitState):
            self.state = WaitState(_coerce_enum(self.state, WaitState, "state"))
        if self.load_state is not None and not isinstance(self.load_state, LoadState):
            self.load_state = LoadState(_coerce_enum(self.load_state, LoadState, "load_state"))
        self.validate()

    def validate(self) -> None:
        """Validate that at least one wait condition is set with valid bounds."""
        if (
            self.duration_ms is None
            and self.selector is None
            and self.text is None
            and self.url is None
            and self.load_state is None
        ):
            msg = (
                "Specify at least one wait condition: "
                "'duration_ms', 'selector', 'text', 'url', or 'load_state'."
            )
            raise InvalidRequestError(msg, details={"field": "wait"})
        if self.duration_ms is not None:
            _validate_nonnegative_int(self.duration_ms, "duration_ms")
        _validate_optional_nonempty(self.selector, "selector")
        _validate_optional_nonempty(self.text, "text")
        _validate_optional_nonempty(self.url, "url")
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize WaitOptions to a JSON-compatible dictionary."""
        return {
            "duration_ms": self.duration_ms,
            "selector": self.selector,
            "state": self.state.value,
            "text": self.text,
            "url": self.url,
            "load_state": self.load_state.value if self.load_state is not None else None,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> WaitOptions:
        """Deserialize and validate WaitOptions from a mapping."""
        duration_ms = _opt_int(raw, "duration_ms", default=None)
        if duration_ms is None and "ms" in raw:
            duration_ms = _opt_int(raw, "ms", default=None)
        raw_load = raw.get("load_state")
        load_state = (
            LoadState(_coerce_enum(raw_load, LoadState, "load_state"))
            if raw_load is not None
            else None
        )
        default_state = WaitState.VISIBLE.value
        state = WaitState(_coerce_enum(raw.get("state", default_state), WaitState, "state"))
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            duration_ms=duration_ms,
            selector=_opt_str(raw, "selector"),
            state=state,
            text=_opt_str(raw, "text"),
            url=_opt_str(raw, "url"),
            load_state=load_state,
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


def _opt_nullable_bool(raw: Mapping[str, object], key: str) -> bool | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean or null."
    raise InvalidRequestError(msg, details={"field": key})


def _prefixed_target_from_dict(raw: Mapping[str, object], prefix: str) -> ElementTarget:
    nested = raw.get(prefix)
    if nested is not None:
        if not isinstance(nested, dict):
            msg = f"Field '{prefix}' must be an object."
            raise InvalidRequestError(msg, details={"field": prefix})
        return ElementTarget(
            ref=_opt_str(nested, "ref"),
            selector=_opt_str(nested, "selector"),
            x=_opt_float(nested, "x"),
            y=_opt_float(nested, "y"),
        )
    return ElementTarget(
        ref=_opt_str(raw, f"{prefix}_ref"),
        selector=_opt_str(raw, f"{prefix}_selector"),
        x=_opt_float(raw, f"{prefix}_x"),
        y=_opt_float(raw, f"{prefix}_y"),
    )


@dataclass
class ScreenshotOptions:
    """Validated options for `page.screenshot`."""

    target: ElementTarget | None = None
    path: str | None = None
    full_page: bool = False
    image_format: ScreenshotFormat = ScreenshotFormat.PNG
    quality: int | None = None
    include_base64: bool | None = None
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize enum/target values and validate screenshot options."""
        if self.target is not None and self.target.is_empty:
            self.target = None
        if not isinstance(self.image_format, ScreenshotFormat):
            self.image_format = ScreenshotFormat(
                _coerce_enum(self.image_format, ScreenshotFormat, "format")
            )
        self.validate()

    def validate(self) -> None:
        """Validate target compatibility, format/quality constraints, and timeout."""
        if self.target is not None:
            self.target.require_target(allow_coordinates=False)
            if self.full_page:
                msg = "Cannot combine 'full_page=True' with an element target."
                raise InvalidRequestError(msg, details={"field": "full_page"})
        _validate_optional_nonempty(self.path, "path")
        if self.quality is not None:
            if (
                isinstance(self.quality, bool)
                or self.quality < MIN_JPEG_QUALITY
                or self.quality > MAX_JPEG_QUALITY
            ):
                msg = f"Field 'quality' must be between {MIN_JPEG_QUALITY} and {MAX_JPEG_QUALITY}."
                raise InvalidRequestError(msg, details={"field": "quality"})
            if self.image_format is not ScreenshotFormat.JPEG:
                msg = "Field 'quality' is only supported when format is 'jpeg'."
                raise InvalidRequestError(msg, details={"field": "quality"})
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize ScreenshotOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict() if self.target is not None else None,
            "path": self.path,
            "full_page": self.full_page,
            "format": self.image_format.value,
            "quality": self.quality,
            "include_base64": self.include_base64,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> ScreenshotOptions:
        """Deserialize and validate ScreenshotOptions from a mapping."""
        default_fmt = ScreenshotFormat.PNG.value
        image_format = ScreenshotFormat(
            _coerce_enum(raw.get("format", default_fmt), ScreenshotFormat, "format")
        )
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            target=_optional_target_from_dict(raw),
            path=_opt_str(raw, "path"),
            full_page=_opt_bool(raw, "full_page", default=False),
            image_format=image_format,
            quality=_opt_int(raw, "quality", default=None),
            include_base64=_opt_nullable_bool(raw, "include_base64"),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class UploadOptions:
    """Validated options for `page.upload`."""

    target: ElementTarget
    files: tuple[str, ...] = ()
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize tuple fields and validate upload options."""
        self.files = tuple(self.files)
        self.validate()

    def validate(self) -> None:
        """Validate target input node, file list, and timeout."""
        self.target.require_target(allow_coordinates=False)
        if not self.files:
            msg = "Field 'files' must contain at least one file path."
            raise InvalidRequestError(msg, details={"field": "files"})
        for file_path in self.files:
            if not isinstance(file_path, str) or not file_path:
                msg = "Each item in 'files' must be a non-empty file path string."
                raise InvalidRequestError(msg, details={"field": "files"})
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize UploadOptions to a JSON-compatible dictionary."""
        return {
            "target": self.target.to_dict(),
            "files": list(self.files),
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> UploadOptions:
        """Deserialize and validate UploadOptions from a mapping."""
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            target=ElementTarget.from_dict(raw),
            files=_extract_str_items(raw, "files", "file"),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class DragOptions:
    """Validated options for `page.drag`."""

    source: ElementTarget
    target: ElementTarget
    steps: int = DEFAULT_DRAG_STEPS
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Validate drag source, target, steps, and timeout."""
        self.validate()

    def validate(self) -> None:
        """Validate source, destination target, step count, and timeout."""
        self.source.require_target(allow_coordinates=True)
        self.target.require_target(allow_coordinates=True)
        if isinstance(self.steps, bool) or self.steps < 1 or self.steps > MAX_DRAG_STEPS:
            msg = f"Field 'steps' must be between 1 and {MAX_DRAG_STEPS}."
            raise InvalidRequestError(msg, details={"field": "steps"})
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize DragOptions to a JSON-compatible dictionary."""
        return {
            "source": self.source.to_dict(),
            "target": self.target.to_dict(),
            "steps": self.steps,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> DragOptions:
        """Deserialize and validate DragOptions from a mapping."""
        source = _prefixed_target_from_dict(raw, "source")
        target = (
            ElementTarget.from_dict(raw)
            if "target" in raw or any(k in raw for k in ("ref", "selector", "x", "y"))
            else _prefixed_target_from_dict(raw, "target")
        )
        steps = _opt_int(raw, "steps", default=DEFAULT_DRAG_STEPS)
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            source=source,
            target=target,
            steps=steps if steps is not None else DEFAULT_DRAG_STEPS,
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )


@dataclass
class DialogOptions:
    """Validated options for `page.dialog`."""

    action: DialogAction = DialogAction.STATUS
    prompt_text: str | None = None
    persistent: bool = False
    arm: bool = True

    def __post_init__(self) -> None:
        """Normalize dialog action enum and validate field combinations."""
        if not isinstance(self.action, DialogAction):
            self.action = DialogAction(_coerce_enum(self.action, DialogAction, "action"))
        self.validate()

    def validate(self) -> None:
        """Ensure prompt_text is only specified with DialogAction.ACCEPT."""
        if self.prompt_text is not None and self.action is not DialogAction.ACCEPT:
            msg = "Field 'prompt_text' is only valid when dialog action is 'accept'."
            raise InvalidRequestError(msg, details={"field": "prompt_text"})

    def to_dict(self) -> dict[str, object]:
        """Serialize DialogOptions to a JSON-compatible dictionary."""
        return {
            "action": self.action.value,
            "prompt_text": self.prompt_text,
            "persistent": self.persistent,
            "arm": self.arm,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> DialogOptions:
        """Deserialize and validate DialogOptions from a mapping."""
        default_action = DialogAction.STATUS.value
        action = DialogAction(
            _coerce_enum(raw.get("action", default_action), DialogAction, "action")
        )
        return cls(
            action=action,
            prompt_text=_opt_str(raw, "prompt_text"),
            persistent=_opt_bool(raw, "persistent", default=False),
            arm=_opt_bool(raw, "arm", default=True),
        )


@dataclass
class EvalOptions:
    """Validated options for `page.eval`."""

    expression: str
    arg: object = None
    has_arg: bool = False
    target: ElementTarget | None = None
    await_promise: bool = True
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize argument presence/target and validate evaluation options."""
        if self.arg is not None:
            self.has_arg = True
        if self.target is not None and self.target.is_empty:
            self.target = None
        self.validate()

    def validate(self) -> None:
        """Validate expression, optional JSON argument, target scope, and timeout."""
        if not isinstance(self.expression, str) or not self.expression.strip():
            msg = "Field 'expression' must be a non-empty JavaScript string."
            raise InvalidRequestError(msg, details={"field": "expression"})
        if self.target is not None:
            self.target.require_target(allow_coordinates=False)
        if self.has_arg:
            try:
                json.dumps(self.arg, allow_nan=False)
            except (TypeError, ValueError) as exc:
                msg = f"Field 'arg' must be JSON-serializable: {exc}"
                raise InvalidRequestError(msg, details={"field": "arg"}) from exc
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize EvalOptions to a JSON-compatible dictionary."""
        payload: dict[str, object] = {
            "expression": self.expression,
            "target": self.target.to_dict() if self.target is not None else None,
            "await_promise": self.await_promise,
            "timeout_ms": self.timeout_ms,
        }
        if self.has_arg:
            payload["arg"] = self.arg
        return payload

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> EvalOptions:
        """Deserialize and validate EvalOptions from a mapping."""
        has_arg = "arg" in raw
        arg = raw.get("arg") if has_arg else None
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            expression=_req_nonempty_str(raw, "expression"),
            arg=arg,
            has_arg=has_arg,
            target=_optional_target_from_dict(raw),
            await_promise=_opt_bool(raw, "await_promise", default=True),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )
