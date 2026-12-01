# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Unified element or coordinate interaction target."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _opt_float,
    _opt_str,
    _validate_optional_nonempty,
)
from cloakbrowser_use.protocol.interaction.constants import _CLI_REF_RE

if TYPE_CHECKING:
    from collections.abc import Mapping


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
