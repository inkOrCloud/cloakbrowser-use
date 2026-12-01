# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake browser driver and connection implementations for unit and daemon tests."""

from __future__ import annotations

from tests.fakes.connection import FakeBrowserConnection
from tests.fakes.constants import (
    _AGREE_CHECKBOX_NODE_ID,
    _COUNTRY_SELECT_NODE_ID,
    _EVAL_SLEEP_S,
    _FAKE_JPEG_BYTES,
    _FAKE_PNG_BYTES,
    _FILE_INPUT_NODE_ID,
    _HIDDEN_BTN_NODE_ID,
    _LONG_EVAL_LEN,
    _LONG_STYLE,
    _NAV_LINK_NODE_ID,
    _POPUP_LINK_NODE_ID,
    _SCROLL_HEIGHT,
    _SCROLL_WIDTH,
    _SEARCH_INPUT_NODE_ID,
    _SUBMIT_BTN_NODE_ID,
    _UNSET,
    _VIEWPORT_HEIGHT,
    _VIEWPORT_WIDTH,
)
from tests.fakes.devices import (
    ElementNotStableError,
    FakeDialog,
    FakeKeyboard,
    FakeMouse,
    _FakeLocator,
)
from tests.fakes.dom_data import _default_ax_nodes, _default_dom_document, _extra_form_ax_nodes
from tests.fakes.driver import FakeBrowserDriver
from tests.fakes.page import FakePage

__all__ = [
    "_AGREE_CHECKBOX_NODE_ID",
    "_COUNTRY_SELECT_NODE_ID",
    "_EVAL_SLEEP_S",
    "_FAKE_JPEG_BYTES",
    "_FAKE_PNG_BYTES",
    "_FILE_INPUT_NODE_ID",
    "_HIDDEN_BTN_NODE_ID",
    "_LONG_EVAL_LEN",
    "_LONG_STYLE",
    "_NAV_LINK_NODE_ID",
    "_POPUP_LINK_NODE_ID",
    "_SCROLL_HEIGHT",
    "_SCROLL_WIDTH",
    "_SEARCH_INPUT_NODE_ID",
    "_SUBMIT_BTN_NODE_ID",
    "_UNSET",
    "_VIEWPORT_HEIGHT",
    "_VIEWPORT_WIDTH",
    "ElementNotStableError",
    "FakeBrowserConnection",
    "FakeBrowserDriver",
    "FakeDialog",
    "FakeKeyboard",
    "FakeMouse",
    "FakePage",
    "_FakeLocator",
    "_default_ax_nodes",
    "_default_dom_document",
    "_extra_form_ax_nodes",
]
