# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page state, DOM snapshot, AXTree, and element reference protocol contracts."""

from __future__ import annotations

from cloakbrowser_use.protocol.page._validation import (
    _opt_bool,
    _opt_float,
    _opt_int,
    _opt_str,
    _req_bool,
    _req_float,
    _req_int,
    _req_nonempty_str,
    _req_str,
    _require_mapping,
    _validate_optional_nonempty,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.page.constants import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    DomFormat,
)
from cloakbrowser_use.protocol.page.element_ref import (
    ElementRefEntry,
)
from cloakbrowser_use.protocol.page.options import (
    AxTreeOptions,
    DomSnapshotOptions,
)
from cloakbrowser_use.protocol.page.state import (
    ActiveElementInfo,
    FrameInfo,
    PageState,
    ScrollState,
    ViewportState,
)

__all__ = [
    "DEFAULT_AXTREE_MAX_DEPTH",
    "DEFAULT_AXTREE_MAX_NODES",
    "DEFAULT_DOM_MAX_CHARS",
    "DEFAULT_DOM_MAX_DEPTH",
    "DEFAULT_DOM_MAX_NODES",
    "ActiveElementInfo",
    "AxTreeOptions",
    "DomFormat",
    "DomSnapshotOptions",
    "ElementRefEntry",
    "FrameInfo",
    "PageState",
    "ScrollState",
    "ViewportState",
    "_opt_bool",
    "_opt_float",
    "_opt_int",
    "_opt_str",
    "_req_bool",
    "_req_float",
    "_req_int",
    "_req_nonempty_str",
    "_req_str",
    "_require_mapping",
    "_validate_optional_nonempty",
    "_validate_positive_int",
]
