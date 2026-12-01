# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page interaction target and action option protocol contracts."""

from __future__ import annotations

from cloakbrowser_use.protocol.interaction._validation import (
    _coerce_enum,
    _extract_int_items,
    _extract_str_items,
    _opt_bool,
    _opt_float,
    _opt_int,
    _opt_nullable_bool,
    _opt_str,
    _req_nonempty_str,
    _req_str,
    _validate_nonnegative_int,
    _validate_optional_nonempty,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.interaction.constants import (
    _CLI_REF_RE,
    DEFAULT_DRAG_STEPS,
    DEFAULT_INTERACTION_TIMEOUT_MS,
    DEFAULT_SCROLL_AMOUNT,
    MAX_CLICK_COUNT,
    MAX_DRAG_STEPS,
    MAX_JPEG_QUALITY,
    MIN_JPEG_QUALITY,
    VALID_MODIFIERS,
    DialogAction,
    LoadState,
    MouseButton,
    ScreenshotFormat,
    ScrollDirection,
    WaitState,
)
from cloakbrowser_use.protocol.interaction.dialog import (
    DialogOptions,
)
from cloakbrowser_use.protocol.interaction.eval_options import (
    EvalOptions,
)
from cloakbrowser_use.protocol.interaction.keyboard import (
    CheckOptions,
    FillOptions,
    PressOptions,
    SelectOptions,
    TypeOptions,
)
from cloakbrowser_use.protocol.interaction.pointer import (
    ClickOptions,
    HoverOptions,
    ScrollOptions,
)
from cloakbrowser_use.protocol.interaction.screenshot import (
    ScreenshotOptions,
)
from cloakbrowser_use.protocol.interaction.target import (
    ElementTarget,
    _optional_target_from_dict,
    _prefixed_target_from_dict,
)
from cloakbrowser_use.protocol.interaction.transfer import (
    DragOptions,
    UploadOptions,
)
from cloakbrowser_use.protocol.interaction.wait import (
    WaitOptions,
)

__all__ = [
    "DEFAULT_DRAG_STEPS",
    "DEFAULT_INTERACTION_TIMEOUT_MS",
    "DEFAULT_SCROLL_AMOUNT",
    "MAX_CLICK_COUNT",
    "MAX_DRAG_STEPS",
    "MAX_JPEG_QUALITY",
    "MIN_JPEG_QUALITY",
    "VALID_MODIFIERS",
    "_CLI_REF_RE",
    "CheckOptions",
    "ClickOptions",
    "DialogAction",
    "DialogOptions",
    "DragOptions",
    "ElementTarget",
    "EvalOptions",
    "FillOptions",
    "HoverOptions",
    "LoadState",
    "MouseButton",
    "PressOptions",
    "ScreenshotFormat",
    "ScreenshotOptions",
    "ScrollDirection",
    "ScrollOptions",
    "SelectOptions",
    "TypeOptions",
    "UploadOptions",
    "WaitOptions",
    "WaitState",
    "_coerce_enum",
    "_extract_int_items",
    "_extract_str_items",
    "_opt_bool",
    "_opt_float",
    "_opt_int",
    "_opt_nullable_bool",
    "_opt_str",
    "_optional_target_from_dict",
    "_prefixed_target_from_dict",
    "_req_nonempty_str",
    "_req_str",
    "_validate_nonnegative_int",
    "_validate_optional_nonempty",
    "_validate_positive_int",
]
