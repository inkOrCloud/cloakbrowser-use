# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""File upload and drag option contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _extract_str_items,
    _opt_int,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.interaction.constants import (
    DEFAULT_DRAG_STEPS,
    DEFAULT_INTERACTION_TIMEOUT_MS,
    MAX_DRAG_STEPS,
)
from cloakbrowser_use.protocol.interaction.target import (
    ElementTarget,
    _prefixed_target_from_dict,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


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
