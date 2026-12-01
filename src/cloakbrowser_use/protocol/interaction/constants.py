# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Interaction constants and enums."""

from __future__ import annotations

import re
from enum import Enum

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
