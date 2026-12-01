# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared constants for page inspection collectors."""

from __future__ import annotations

MAX_ATTR_VALUE_LEN = 200
MAX_ACTIVE_TEXT_LEN = 120
SCROLL_EPSILON = 1.0

DOM_NODE_TYPE_ELEMENT = 1
DOM_NODE_TYPE_TEXT = 3
DOM_NODE_TYPE_DOCUMENT = 9
PAIR_STRIDE = 2

SKIP_DOM_TAGS = frozenset({"script", "style", "noscript", "template"})
NON_REF_DOM_TAGS = frozenset(
    {
        "html",
        "head",
        "body",
        "meta",
        "link",
        "script",
        "style",
        "noscript",
        "template",
        "title",
        "br",
        "hr",
    }
)
BLOCK_DOM_TAGS = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "form",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "td",
        "th",
        "tr",
        "ul",
    }
)

INTERACTIVE_AX_ROLES = frozenset(
    {
        "button",
        "checkbox",
        "combobox",
        "gridcell",
        "link",
        "listbox",
        "menu",
        "menubar",
        "menuitem",
        "menuitemcheckbox",
        "menuitemradio",
        "option",
        "radio",
        "scrollbar",
        "searchbox",
        "slider",
        "spinbutton",
        "switch",
        "tab",
        "textbox",
        "treeitem",
    }
)
NON_REF_AX_ROLES = frozenset(
    {
        "RootWebArea",
        "WebArea",
        "StaticText",
        "InlineTextBox",
        "LineBreak",
        "Iframe",
    }
)
COLLAPSIBLE_AX_ROLES = frozenset({"generic", "none", "presentation", "InlineTextBox"})
KEEP_AX_PROPERTIES = frozenset(
    {
        "autocomplete",
        "checked",
        "disabled",
        "editable",
        "expanded",
        "focusable",
        "focused",
        "haspopup",
        "keyshortcuts",
        "level",
        "modal",
        "multiselectable",
        "pressed",
        "readonly",
        "required",
        "selected",
        "url",
        "valuemax",
        "valuemin",
        "valuetext",
    }
)
CDP_SAFE_ERRORS = (OSError, RuntimeError, TimeoutError, TypeError, ValueError, KeyError)
