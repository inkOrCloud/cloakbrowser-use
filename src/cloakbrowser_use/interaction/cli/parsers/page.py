# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Core ``page`` argparse group."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.parsers.advanced import _add_page_advanced_parsers
from cloakbrowser_use.interaction.cli.parsers.input import _add_page_input_parsers
from cloakbrowser_use.interaction.cli.parsers.nav_wait import _add_page_nav_wait_parsers
from cloakbrowser_use.interaction.cli.parsers.pointer import _add_page_pointer_parsers
from cloakbrowser_use.protocol.page import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    DomFormat,
)
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    import argparse


def _add_page_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    page_parser = subparsers.add_parser(
        "page",
        parents=[common],
        help="Navigate and inspect the active page (state, DOM, AXTree).",
    )
    page_sub = page_parser.add_subparsers(dest="page_command")

    info_parser = page_sub.add_parser(
        "info",
        parents=[common],
        help="Inspect the active page URL and title.",
    )
    info_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    goto_parser = page_sub.add_parser(
        "goto",
        parents=[common],
        help="Navigate the active page to a URL.",
    )
    goto_parser.add_argument("url", help="Target URL.")
    goto_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    state_parser = page_sub.add_parser(
        "state",
        parents=[common],
        help="Read active page runtime state, viewport, scroll, frames, and focus.",
    )
    state_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    dom_parser = page_sub.add_parser(
        "dom",
        parents=[common],
        help="Capture DOM tree, HTML, or cleaned text of the active page.",
    )
    dom_parser.add_argument(
        "--format",
        choices=[fmt.value for fmt in DomFormat],
        default=DomFormat.TREE.value,
        help="DOM output format (tree, html, or text).",
    )
    dom_parser.add_argument("--selector", default=None, help="Optional CSS selector scope.")
    dom_parser.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_DOM_MAX_DEPTH,
        help="Maximum DOM tree depth.",
    )
    dom_parser.add_argument(
        "--max-nodes",
        type=int,
        default=DEFAULT_DOM_MAX_NODES,
        help="Maximum DOM nodes in tree mode.",
    )
    dom_parser.add_argument(
        "--max-chars",
        type=int,
        default=DEFAULT_DOM_MAX_CHARS,
        help="Maximum characters in html or text mode.",
    )
    dom_parser.add_argument(
        "--no-pierce-shadow",
        action="store_false",
        dest="pierce_shadow",
        default=True,
        help="Do not pierce shadow roots or same-origin iframe documents.",
    )
    dom_parser.add_argument(
        "--no-attributes",
        action="store_false",
        dest="include_attributes",
        default=True,
        help="Omit element attributes in tree mode.",
    )
    dom_parser.add_argument(
        "--no-refs",
        action="store_false",
        dest="assign_refs",
        default=True,
        help="Do not assign element refs (e1, e2, ...) in tree mode.",
    )
    dom_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    ax_parser = page_sub.add_parser(
        "axtree",
        parents=[common],
        help="Capture and compact the accessibility tree of the active page.",
    )
    ax_parser.add_argument(
        "--interactive-only",
        action="store_true",
        default=False,
        help="Keep only interactive, focusable, or editable nodes.",
    )
    ax_parser.add_argument(
        "--no-compact",
        action="store_false",
        dest="compact",
        default=True,
        help="Keep ignored and structural wrapper nodes.",
    )
    ax_parser.add_argument(
        "--raw",
        action="store_true",
        default=False,
        help="Return raw CDP Accessibility.getFullAXTree nodes without compaction.",
    )
    ax_parser.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_AXTREE_MAX_DEPTH,
        help="Maximum AXTree depth.",
    )
    ax_parser.add_argument(
        "--max-nodes",
        type=int,
        default=DEFAULT_AXTREE_MAX_NODES,
        help="Maximum AXTree nodes returned.",
    )
    ax_parser.add_argument(
        "--frame-id",
        default=None,
        help="Optional CDP frameId to scope the AXTree.",
    )
    ax_parser.add_argument(
        "--no-refs",
        action="store_false",
        dest="assign_refs",
        default=True,
        help="Do not assign element refs (e1, e2, ...) to AXTree nodes.",
    )
    ax_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
    _add_page_pointer_parsers(page_sub, common)
    _add_page_input_parsers(page_sub, common)
    _add_page_nav_wait_parsers(page_sub, common)
    _add_page_advanced_parsers(page_sub, common)
