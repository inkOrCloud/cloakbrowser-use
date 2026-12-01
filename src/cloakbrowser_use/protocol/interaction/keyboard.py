# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Input option contracts: fill, type, press, select, check."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _extract_int_items,
    _extract_str_items,
    _opt_bool,
    _opt_int,
    _req_nonempty_str,
    _req_str,
    _validate_nonnegative_int,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.interaction.constants import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
)
from cloakbrowser_use.protocol.interaction.target import (
    ElementTarget,
    _optional_target_from_dict,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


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
