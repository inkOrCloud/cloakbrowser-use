# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Default fake DOM document and accessibility-tree fixtures."""

from __future__ import annotations

from tests.fakes.constants import (
    _AGREE_CHECKBOX_NODE_ID,
    _COUNTRY_SELECT_NODE_ID,
    _FILE_INPUT_NODE_ID,
    _HIDDEN_BTN_NODE_ID,
    _LONG_STYLE,
)


def _default_dom_document(url: str, title: str) -> dict[str, object]:
    return {
        "nodeId": 1,
        "nodeType": 9,
        "nodeName": "#document",
        "children": [
            {
                "nodeId": 2,
                "backendNodeId": 2,
                "nodeType": 1,
                "nodeName": "HTML",
                "localName": "html",
                "children": [
                    {
                        "nodeId": 3,
                        "backendNodeId": 3,
                        "nodeType": 1,
                        "nodeName": "BODY",
                        "localName": "body",
                        "children": [
                            {
                                "nodeId": 4,
                                "backendNodeId": 4,
                                "nodeType": 1,
                                "nodeName": "SCRIPT",
                                "localName": "script",
                                "children": [
                                    {"nodeId": 5, "nodeType": 3, "nodeValue": "console.log(1);"}
                                ],
                            },
                            {
                                "nodeId": 6,
                                "backendNodeId": 6,
                                "nodeType": 1,
                                "nodeName": "MAIN",
                                "localName": "main",
                                "attributes": ["id", "app", "data-style", _LONG_STYLE],
                                "children": [
                                    {
                                        "nodeId": 7,
                                        "backendNodeId": 7,
                                        "nodeType": 1,
                                        "nodeName": "H1",
                                        "localName": "h1",
                                        "children": [
                                            {
                                                "nodeId": 8,
                                                "nodeType": 3,
                                                "nodeValue": title or url,
                                            }
                                        ],
                                    },
                                    {
                                        "nodeId": 9,
                                        "backendNodeId": 9,
                                        "nodeType": 1,
                                        "nodeName": "BUTTON",
                                        "localName": "button",
                                        "attributes": ["id", "submit-btn", "type", "button"],
                                        "children": [
                                            {"nodeId": 10, "nodeType": 3, "nodeValue": "Submit"}
                                        ],
                                    },
                                ],
                            },
                            {
                                "nodeId": 11,
                                "backendNodeId": 11,
                                "nodeType": 1,
                                "nodeName": "CUSTOM-WIDGET",
                                "localName": "custom-widget",
                                "shadowRoots": [
                                    {
                                        "nodeId": 12,
                                        "nodeType": 11,
                                        "shadowRootType": "open",
                                        "children": [
                                            {
                                                "nodeId": 13,
                                                "backendNodeId": 13,
                                                "nodeType": 1,
                                                "nodeName": "BUTTON",
                                                "localName": "button",
                                                "attributes": ["class", "shadow-btn"],
                                                "children": [
                                                    {
                                                        "nodeId": 14,
                                                        "nodeType": 3,
                                                        "nodeValue": "Shadow Action",
                                                    }
                                                ],
                                            }
                                        ],
                                    }
                                ],
                            },
                        ],
                    }
                ],
            }
        ],
    }


def _default_ax_nodes(title: str) -> list[dict[str, object]]:
    return [
        {
            "nodeId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "RootWebArea"},
            "name": {"type": "computedString", "value": title},
            "backendDOMNodeId": 1,
            "childIds": ["ax2", "ax3", "ax6"],
        },
        {
            "nodeId": "ax2",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "heading"},
            "name": {"type": "computedString", "value": title},
            "backendDOMNodeId": 7,
            "properties": [{"name": "level", "value": {"type": "integer", "value": 1}}],
            "childIds": [],
        },
        {
            "nodeId": "ax3",
            "parentId": "ax1",
            "ignored": True,
            "role": {"type": "role", "value": "generic"},
            "childIds": ["ax4"],
        },
        {
            "nodeId": "ax4",
            "parentId": "ax3",
            "ignored": False,
            "role": {"type": "role", "value": "button"},
            "name": {"type": "computedString", "value": "Submit"},
            "backendDOMNodeId": 9,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
                {"name": "disabled", "value": {"type": "booleanOrUndefined", "value": False}},
            ],
            "childIds": ["ax5"],
        },
        {
            "nodeId": "ax5",
            "parentId": "ax4",
            "ignored": False,
            "role": {"type": "role", "value": "StaticText"},
            "name": {"type": "computedString", "value": "Submit"},
            "childIds": [],
        },
        {
            "nodeId": "ax6",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "generic"},
            "childIds": ["ax7"],
        },
        {
            "nodeId": "ax7",
            "parentId": "ax6",
            "ignored": False,
            "role": {"type": "role", "value": "textbox"},
            "name": {"type": "computedString", "value": "Search"},
            "backendDOMNodeId": 15,
            "properties": [
                {"name": "editable", "value": {"type": "string", "value": "plaintext"}},
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
    ]


def _extra_form_ax_nodes() -> list[dict[str, object]]:
    return [
        {
            "nodeId": "ax8",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "combobox"},
            "name": {"type": "computedString", "value": "Country"},
            "backendDOMNodeId": _COUNTRY_SELECT_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
        {
            "nodeId": "ax9",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "checkbox"},
            "name": {"type": "computedString", "value": "Agree"},
            "backendDOMNodeId": _AGREE_CHECKBOX_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
        {
            "nodeId": "ax10",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "button"},
            "name": {"type": "computedString", "value": "Hidden"},
            "backendDOMNodeId": _HIDDEN_BTN_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
        {
            "nodeId": "ax11",
            "parentId": "ax1",
            "ignored": False,
            "role": {"type": "role", "value": "button"},
            "name": {"type": "computedString", "value": "Choose File"},
            "backendDOMNodeId": _FILE_INPUT_NODE_ID,
            "properties": [
                {"name": "focusable", "value": {"type": "booleanOrUndefined", "value": True}},
            ],
            "childIds": [],
        },
    ]
