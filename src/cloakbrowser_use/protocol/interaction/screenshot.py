# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Screenshot option contract for `page.screenshot`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _coerce_enum,
    _opt_bool,
    _opt_int,
    _opt_nullable_bool,
    _opt_str,
    _validate_optional_nonempty,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.interaction.constants import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
    MAX_JPEG_QUALITY,
    MIN_JPEG_QUALITY,
    ScreenshotFormat,
)
from cloakbrowser_use.protocol.interaction.target import (
    _optional_target_from_dict,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from cloakbrowser_use.protocol.interaction.target import (
        ElementTarget,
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
