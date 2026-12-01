# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page DOM and AXTree constants and enums."""

from __future__ import annotations

from enum import Enum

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
