# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page inspection collectors for page.state, page.dom, and page.axtree."""

from __future__ import annotations

from cloakbrowser_use.service.page_inspector.axtree import collect_page_axtree
from cloakbrowser_use.service.page_inspector.common import CDPSender, PageInspectContext
from cloakbrowser_use.service.page_inspector.dom import collect_page_dom
from cloakbrowser_use.service.page_inspector.state import collect_page_state

__all__ = [
    "CDPSender",
    "PageInspectContext",
    "collect_page_axtree",
    "collect_page_dom",
    "collect_page_state",
]
