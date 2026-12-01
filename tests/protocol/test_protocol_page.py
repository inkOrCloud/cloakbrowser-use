# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Unit tests for page state, element ref, DOM and AXTree protocol models."""

from __future__ import annotations

import pytest

from cloakbrowser_use.protocol import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    ActiveElementInfo,
    AxTreeOptions,
    DomFormat,
    DomSnapshotOptions,
    ElementNotFoundError,
    ElementRefEntry,
    ErrorCode,
    FrameInfo,
    InvalidRequestError,
    PageState,
    ScrollState,
    ViewportState,
)


def test_page_state_and_element_ref_roundtrip() -> None:
    """Verify PageState, ElementRefEntry, and ElementNotFoundError serialization."""
    state = PageState(
        tab_id="t1",
        url="https://example.com",
        title="Example",
        ready_state="complete",
        visibility_state="visible",
        has_focus=True,
        lang="en",
        charset="UTF-8",
        viewport=ViewportState(width=1280, height=720, device_pixel_ratio=2.0, scale=1.0),
        scroll=ScrollState(
            x=0.0,
            y=100.0,
            scroll_width=1280.0,
            scroll_height=2000.0,
            max_x=0.0,
            max_y=1280.0,
            at_top=False,
            at_bottom=False,
        ),
        frames=(FrameInfo(frame_id="F1", url="https://example.com", is_main=True),),
        active_element=ActiveElementInfo(
            tag="input",
            element_id="q",
            name="q",
            role="searchbox",
            input_type="text",
            is_editable=True,
        ),
        browser_id="proc_1",
        connection_id="cdp_1",
    )
    assert PageState.from_dict(state.to_dict()) == state

    entry = ElementRefEntry(
        ref="e1",
        backend_node_id=42,
        tab_id="t1",
        snapshot_id="snap_1",
        source="axtree",
        role="button",
        name="Submit",
    )
    assert ElementRefEntry.from_dict(entry.to_dict()) == entry

    err = ElementNotFoundError("e99")
    assert err.code is ErrorCode.ELEMENT_NOT_FOUND
    assert err.details == {"target": "e99"}


def test_dom_and_axtree_options_defaults_and_validation() -> None:
    """Verify DomSnapshotOptions and AxTreeOptions round-trips and bounds checks."""
    dom_defaults = DomSnapshotOptions()
    assert dom_defaults.output_format is DomFormat.TREE
    assert dom_defaults.max_depth == DEFAULT_DOM_MAX_DEPTH
    assert dom_defaults.max_nodes == DEFAULT_DOM_MAX_NODES
    assert dom_defaults.max_chars == DEFAULT_DOM_MAX_CHARS
    assert DomSnapshotOptions.from_dict(dom_defaults.to_dict()) == dom_defaults

    dom_custom = DomSnapshotOptions.from_dict(
        {"format": "text", "selector": "#main", "max_depth": None, "pierce_shadow": False}
    )
    assert dom_custom.output_format is DomFormat.TEXT
    assert dom_custom.selector == "#main"
    assert dom_custom.max_depth is None
    assert dom_custom.pierce_shadow is False

    ax_defaults = AxTreeOptions()
    assert ax_defaults.max_depth == DEFAULT_AXTREE_MAX_DEPTH
    assert ax_defaults.max_nodes == DEFAULT_AXTREE_MAX_NODES
    assert AxTreeOptions.from_dict(ax_defaults.to_dict()) == ax_defaults

    for invalid_dom in (
        {"format": "xml"},
        {"max_depth": 0},
        {"max_nodes": 0},
        {"max_chars": -1},
        {"selector": ""},
    ):
        with pytest.raises(InvalidRequestError):
            DomSnapshotOptions.from_dict(invalid_dom)

    for invalid_ax in ({"max_depth": 0}, {"max_nodes": 0}, {"frame_id": ""}):
        with pytest.raises(InvalidRequestError):
            AxTreeOptions.from_dict(invalid_ax)
