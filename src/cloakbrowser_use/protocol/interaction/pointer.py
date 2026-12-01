# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Pointer interaction option contracts: click, hover, scroll."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _coerce_enum,
    _opt_bool,
    _opt_float,
    _opt_int,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.interaction.constants import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
    DEFAULT_SCROLL_AMOUNT,
    MAX_CLICK_COUNT,
    VALID_MODIFIERS,
    MouseButton,
    ScrollDirection,
)
from cloakbrowser_use.protocol.interaction.target import (
    ElementTarget,
    _optional_target_from_dict,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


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
