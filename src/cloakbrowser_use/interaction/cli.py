# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Agent-friendly CLI entrypoint for cloakbrowser-use."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.client import AgentClient
from cloakbrowser_use.interaction.formatter import format_daemon_status, format_response
from cloakbrowser_use.protocol.errors import (
    CloakBrowserUseError,
    ErrorCode,
    InvalidRequestError,
)
from cloakbrowser_use.protocol.interaction import (
    DEFAULT_DRAG_STEPS,
    DEFAULT_INTERACTION_TIMEOUT_MS,
    DEFAULT_SCROLL_AMOUNT,
    CheckOptions,
    ClickOptions,
    DialogAction,
    DialogOptions,
    DragOptions,
    ElementTarget,
    EvalOptions,
    FillOptions,
    HoverOptions,
    LoadState,
    MouseButton,
    PressOptions,
    ScreenshotFormat,
    ScreenshotOptions,
    ScrollDirection,
    ScrollOptions,
    SelectOptions,
    TypeOptions,
    UploadOptions,
    WaitOptions,
    WaitState,
)
from cloakbrowser_use.protocol.messages import ActionRequest, ActionResponse, ErrorDetail
from cloakbrowser_use.protocol.page import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    AxTreeOptions,
    DomFormat,
    DomSnapshotOptions,
)
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID, SessionConfig, SessionMode
from cloakbrowser_use.service.daemon import (
    default_socket_path,
    probe_daemon,
    spawn_daemon_process,
)

if TYPE_CHECKING:
    from collections.abc import Callable

PACKAGE_NAME = "cloakbrowser-use"
PACKAGE_VERSION = "0.1.0"
_FILL_PAIR_ARG_COUNT = 2
_UPLOAD_PAIR_MIN_ARGS = 2


def _common_options_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--socket",
        type=Path,
        default=argparse.SUPPRESS,
        help="Path to the daemon Unix Domain Socket.",
    )
    common.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        default=argparse.SUPPRESS,
        help="Output machine-readable JSON.",
    )
    return common


def _add_daemon_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    daemon_parser = subparsers.add_parser(
        "daemon",
        parents=[common],
        help="Manage the background service daemon.",
    )
    daemon_sub = daemon_parser.add_subparsers(dest="daemon_command")
    daemon_sub.add_parser("start", parents=[common], help="Start the background daemon.")
    daemon_sub.add_parser("stop", parents=[common], help="Stop the background daemon.")
    daemon_sub.add_parser("status", parents=[common], help="Show daemon status.")


def _add_session_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    session_parser = subparsers.add_parser(
        "session",
        parents=[common],
        help="Manage persistent browser sessions.",
    )
    session_sub = session_parser.add_subparsers(dest="session_command")

    create_parser = session_sub.add_parser(
        "create",
        parents=[common],
        help="Create a new browser session.",
    )
    create_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
    create_parser.add_argument(
        "--mode",
        choices=[mode.value for mode in SessionMode],
        default=None,
        help="Browser process/CDP mode (launch_shared, launch_isolated, or cdp).",
    )
    create_parser.add_argument("--cdp-url", default=None, help="Attach to an existing CDP URL.")
    create_parser.add_argument("--profile", default=None, help="Persistent browser profile path.")
    mode_group = create_parser.add_mutually_exclusive_group()
    mode_group.add_argument("--headless", action="store_true", default=True, help="Run headless.")
    mode_group.add_argument(
        "--headed",
        action="store_false",
        dest="headless",
        help="Run with a visible browser window.",
    )

    session_sub.add_parser("list", parents=[common], help="List active sessions.")

    info_parser = session_sub.add_parser(
        "info",
        parents=[common],
        help="Inspect an active session.",
    )
    info_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    close_parser = session_sub.add_parser(
        "close",
        parents=[common],
        help="Close an active session.",
    )
    close_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


def _add_tab_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    tab_parser = subparsers.add_parser(
        "tab",
        parents=[common],
        help="Manage tabs within an active browser session.",
    )
    tab_sub = tab_parser.add_subparsers(dest="tab_command")

    list_parser = tab_sub.add_parser("list", parents=[common], help="List open tabs.")
    list_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    create_parser = tab_sub.add_parser("create", parents=[common], help="Open a new tab.")
    create_parser.add_argument("url", nargs="?", default=None, help="Optional target URL.")
    create_parser.add_argument(
        "--background",
        action="store_false",
        dest="activate",
        default=True,
        help="Keep focus on the current active tab instead of switching to the new tab.",
    )
    create_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    switch_parser = tab_sub.add_parser("switch", parents=[common], help="Switch active tab.")
    switch_parser.add_argument("tab_id", help="Tab ID, e.g. t1.")
    switch_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    close_parser = tab_sub.add_parser("close", parents=[common], help="Close a tab.")
    close_parser.add_argument(
        "tab_id",
        nargs="?",
        default=None,
        help="Tab ID to close (defaults to the active tab).",
    )
    close_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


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


def _add_target_options(
    parser: argparse.ArgumentParser,
    *,
    positional: bool,
    allow_coordinates: bool,
) -> None:
    if positional:
        parser.add_argument(
            "target",
            nargs="?",
            default=None,
            help="Element ref (e.g. e1, @e1) or CSS selector.",
        )
    else:
        parser.add_argument(
            "--target",
            default=None,
            help="Element ref (e.g. e1, @e1) or CSS selector.",
        )
    parser.add_argument("--ref", default=None, help="Explicit element ref (e.g. e1).")
    parser.add_argument("--selector", default=None, help="Explicit CSS selector.")
    if allow_coordinates:
        parser.add_argument("--x", type=float, default=None, help="Viewport X coordinate.")
        parser.add_argument("--y", type=float, default=None, help="Viewport Y coordinate.")


def _add_page_pointer_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    click_parser = page_sub.add_parser(
        "click",
        parents=[common],
        help="Click an element ref, CSS selector, or viewport coordinates.",
    )
    _add_target_options(click_parser, positional=True, allow_coordinates=True)
    click_parser.add_argument(
        "--button",
        choices=[btn.value for btn in MouseButton],
        default=MouseButton.LEFT.value,
        help="Mouse button.",
    )
    click_parser.add_argument("--click-count", type=int, default=1, help="Click count (1-3).")
    click_parser.add_argument(
        "--modifier",
        action="append",
        dest="modifiers",
        default=[],
        help="Modifier key (Alt, Control, Meta, Shift, ControlOrMeta).",
    )
    click_parser.add_argument("--force", action="store_true", default=False, help="Bypass checks.")
    click_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    click_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    hover_parser = page_sub.add_parser(
        "hover",
        parents=[common],
        help="Hover over an element ref, CSS selector, or viewport coordinates.",
    )
    _add_target_options(hover_parser, positional=True, allow_coordinates=True)
    hover_parser.add_argument("--force", action="store_true", default=False, help="Bypass checks.")
    hover_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    hover_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    scroll_parser = page_sub.add_parser(
        "scroll",
        parents=[common],
        help="Scroll the page, a container element, or an element into view.",
    )
    scroll_parser.add_argument(
        "direction",
        nargs="?",
        choices=[direction.value for direction in ScrollDirection],
        default=None,
        help="Optional scroll direction (up, down, left, right).",
    )
    _add_target_options(scroll_parser, positional=False, allow_coordinates=True)
    scroll_parser.add_argument(
        "--amount",
        type=int,
        default=DEFAULT_SCROLL_AMOUNT,
        help="Scroll distance in pixels.",
    )
    scroll_parser.add_argument(
        "--delta-x",
        type=float,
        default=None,
        help="Horizontal wheel delta.",
    )
    scroll_parser.add_argument("--delta-y", type=float, default=None, help="Vertical wheel delta.")
    scroll_parser.add_argument(
        "--to-top",
        action="store_true",
        default=False,
        help="Scroll to top.",
    )
    scroll_parser.add_argument(
        "--to-bottom",
        action="store_true",
        default=False,
        help="Scroll to bottom.",
    )
    scroll_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


def _add_page_input_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    fill_parser = page_sub.add_parser(
        "fill",
        parents=[common],
        help="Focus and fill an input element by ref or CSS selector.",
    )
    fill_parser.add_argument(
        "operands",
        nargs="+",
        metavar="TARGET_OR_TEXT",
        help="Pass `<target> <text>`, or `<text>` when --ref/--selector is specified.",
    )
    fill_parser.add_argument("--ref", default=None, help="Explicit element ref.")
    fill_parser.add_argument("--selector", default=None, help="Explicit CSS selector.")
    fill_parser.add_argument(
        "--no-clear",
        action="store_false",
        dest="clear",
        default=True,
        help="Append instead of clearing existing input text.",
    )
    fill_parser.add_argument(
        "--submit",
        action="store_true",
        default=False,
        help="Press Enter after filling.",
    )
    fill_parser.add_argument("--force", action="store_true", default=False, help="Bypass checks.")
    fill_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    fill_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    type_parser = page_sub.add_parser(
        "type",
        parents=[common],
        help="Type text into an optional target or currently focused element.",
    )
    type_parser.add_argument("text", help="Text to type.")
    _add_target_options(type_parser, positional=False, allow_coordinates=False)
    type_parser.add_argument(
        "--clear",
        action="store_true",
        default=False,
        help="Clear existing content before typing.",
    )
    type_parser.add_argument("--submit", action="store_true", default=False, help="Press Enter.")
    type_parser.add_argument("--delay-ms", type=int, default=None, help="Per-key delay in ms.")
    type_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    type_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    press_parser = page_sub.add_parser(
        "press",
        parents=[common],
        help="Press a keyboard key or shortcut.",
    )
    press_parser.add_argument("key", help="Key or shortcut, e.g. Enter or Control+a.")
    _add_target_options(press_parser, positional=False, allow_coordinates=False)
    press_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    press_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    select_parser = page_sub.add_parser(
        "select",
        parents=[common],
        help="Select option(s) inside a <select> element.",
    )
    _add_target_options(select_parser, positional=True, allow_coordinates=False)
    select_parser.add_argument(
        "--value",
        action="append",
        dest="values",
        default=[],
        help="Option value attribute to select (repeatable).",
    )
    select_parser.add_argument(
        "--label",
        action="append",
        dest="labels",
        default=[],
        help="Visible option label text to select (repeatable).",
    )
    select_parser.add_argument(
        "--index",
        action="append",
        type=int,
        dest="indexes",
        default=[],
        help="Zero-based option index to select (repeatable).",
    )
    select_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    select_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    for name, help_text in (
        ("check", "Idempotently check a checkbox or radio input."),
        ("uncheck", "Idempotently uncheck a checkbox input."),
    ):
        chk_parser = page_sub.add_parser(name, parents=[common], help=help_text)
        _add_target_options(chk_parser, positional=True, allow_coordinates=False)
        chk_parser.add_argument(
            "--force",
            action="store_true",
            default=False,
            help="Bypass actionability checks.",
        )
        chk_parser.add_argument(
            "--timeout-ms",
            type=int,
            default=DEFAULT_INTERACTION_TIMEOUT_MS,
            help="Action timeout in milliseconds.",
        )
        chk_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


def _add_page_nav_wait_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    for name, help_text in (
        ("back", "Navigate back in browser history."),
        ("forward", "Navigate forward in browser history."),
        ("reload", "Reload the active page."),
    ):
        nav_parser = page_sub.add_parser(name, parents=[common], help=help_text)
        nav_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    wait_parser = page_sub.add_parser(
        "wait",
        parents=[common],
        help="Wait for a duration, selector state, text, URL, or load state.",
    )
    wait_parser.add_argument("--ms", type=int, default=None, help="Fixed wait duration in ms.")
    wait_parser.add_argument("--selector", default=None, help="CSS selector to wait for.")
    wait_parser.add_argument(
        "--state",
        choices=[state.value for state in WaitState],
        default=WaitState.VISIBLE.value,
        help="Target selector state.",
    )
    wait_parser.add_argument("--text", default=None, help="Substring expected in page text.")
    wait_parser.add_argument("--url", default=None, help="URL substring or glob pattern.")
    wait_parser.add_argument(
        "--load-state",
        choices=[load_state.value for load_state in LoadState],
        default=None,
        help="Document load state to wait for.",
    )
    wait_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Wait timeout in milliseconds.",
    )
    wait_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


def _add_page_advanced_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    shot_parser = page_sub.add_parser(
        "screenshot",
        parents=[common],
        help="Capture a viewport, full-page, or element screenshot.",
    )
    _add_target_options(shot_parser, positional=True, allow_coordinates=False)
    shot_parser.add_argument("--path", default=None, help="Output file path to save image.")
    shot_parser.add_argument("--full-page", action="store_true", default=False, help="Full page.")
    shot_parser.add_argument(
        "--format",
        choices=[fmt.value for fmt in ScreenshotFormat],
        default=ScreenshotFormat.PNG.value,
        help="Image format (png or jpeg).",
    )
    shot_parser.add_argument("--quality", type=int, default=None, help="JPEG quality (0-100).")
    b64_group = shot_parser.add_mutually_exclusive_group()
    b64_group.add_argument(
        "--include-base64",
        action="store_true",
        dest="include_base64",
        default=None,
        help="Include base64 payload even when --path is specified.",
    )
    b64_group.add_argument(
        "--no-base64",
        action="store_false",
        dest="include_base64",
        help="Omit base64 payload from response.",
    )
    shot_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Screenshot timeout in milliseconds.",
    )
    shot_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    upload_parser = page_sub.add_parser(
        "upload",
        parents=[common],
        help="Attach local files to a file input element.",
    )
    upload_parser.add_argument(
        "operands",
        nargs="+",
        metavar="TARGET_AND_FILES",
        help="Pass `<target> <file>...`, or `<file>...` when --ref/--selector is set.",
    )
    upload_parser.add_argument("--ref", default=None, help="Explicit file input ref.")
    upload_parser.add_argument("--selector", default=None, help="Explicit file input selector.")
    upload_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Upload timeout in milliseconds.",
    )
    upload_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    drag_parser = page_sub.add_parser(
        "drag",
        parents=[common],
        help="Drag smoothly from a source target to a destination target.",
    )
    drag_parser.add_argument("source", nargs="?", default=None, help="Source ref or selector.")
    drag_parser.add_argument("target", nargs="?", default=None, help="Target ref or selector.")
    for prefix in ("source", "target"):
        drag_parser.add_argument(f"--{prefix}-ref", default=None, help=f"Explicit {prefix} ref.")
        drag_parser.add_argument(
            f"--{prefix}-selector",
            default=None,
            help=f"Explicit {prefix} CSS selector.",
        )
        drag_parser.add_argument(
            f"--{prefix}-x",
            type=float,
            default=None,
            help=f"{prefix.title()} viewport X coordinate.",
        )
        drag_parser.add_argument(
            f"--{prefix}-y",
            type=float,
            default=None,
            help=f"{prefix.title()} viewport Y coordinate.",
        )
    drag_parser.add_argument(
        "--steps",
        type=int,
        default=DEFAULT_DRAG_STEPS,
        help="Intermediate mouse move steps during drag.",
    )
    drag_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Drag timeout in milliseconds.",
    )
    drag_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    dialog_parser = page_sub.add_parser(
        "dialog",
        parents=[common],
        help="Inspect, accept, dismiss, or arm handling for JavaScript dialogs.",
    )
    dialog_parser.add_argument(
        "dialog_action",
        nargs="?",
        choices=[act.value for act in DialogAction],
        default=DialogAction.STATUS.value,
        help="Dialog action (status, accept, dismiss, clear).",
    )
    dialog_parser.add_argument("--prompt-text", default=None, help="Prompt response text.")
    dialog_parser.add_argument(
        "--persistent",
        action="store_true",
        default=False,
        help="Keep armed auto-handler active across multiple dialogs.",
    )
    dialog_parser.add_argument(
        "--no-arm",
        action="store_false",
        dest="arm",
        default=True,
        help="Do not arm auto-handler if no dialog is currently pending.",
    )
    dialog_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    eval_parser = page_sub.add_parser(
        "eval",
        parents=[common],
        help="Evaluate a JavaScript expression or function on the active page or element.",
    )
    eval_parser.add_argument(
        "expression",
        nargs="?",
        default=None,
        help="JavaScript expression or function source.",
    )
    eval_parser.add_argument("--file", type=Path, default=None, help="Read JS source from a file.")
    eval_parser.add_argument(
        "--stdin",
        action="store_true",
        default=False,
        help="Read JavaScript source from stdin.",
    )
    eval_parser.add_argument(
        "--arg",
        default=None,
        help="Optional JSON-encoded argument passed to the function.",
    )
    _add_target_options(eval_parser, positional=False, allow_coordinates=False)
    eval_parser.add_argument(
        "--no-await",
        action="store_false",
        dest="await_promise",
        default=True,
        help="Do not await returned Promises.",
    )
    eval_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Evaluation timeout in milliseconds.",
    )
    eval_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    common = _common_options_parser()
    parser = argparse.ArgumentParser(
        prog=PACKAGE_NAME,
        description="Agent-friendly CLI and SDK wrapper around CloakBrowser.",
        parents=[common],
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{PACKAGE_NAME} {PACKAGE_VERSION}",
    )

    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("info", parents=[common], help="Show runtime environment details.")
    _add_daemon_parser(subparsers, common)
    _add_session_parser(subparsers, common)
    _add_tab_parser(subparsers, common)
    _add_page_parser(subparsers, common)

    goto_parser = subparsers.add_parser("goto", parents=[common], help="Navigate to a URL.")
    goto_parser.add_argument("url", help="Target URL.")
    goto_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    page_info_parser = subparsers.add_parser(
        "page-info",
        parents=[common],
        help="Inspect the active page URL and title.",
    )
    page_info_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    cdp_parser = subparsers.add_parser(
        "cdp",
        parents=[common],
        help="Send a raw CDP command on the session connection.",
    )
    cdp_parser.add_argument("method", help="CDP method name, e.g. Browser.getVersion.")
    cdp_parser.add_argument("--params", default=None, help="JSON object of CDP parameters.")
    cdp_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
    return parser


def _write_error(
    action: str,
    exc: CloakBrowserUseError,
    *,
    as_json: bool,
    session_id: str | None = None,
) -> int:
    response = ActionResponse.failure(
        ActionRequest(action=action, session_id=session_id),
        ErrorDetail(code=exc.code, message=exc.message, details=exc.details),
    )
    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 1


def _handle_info(*, socket_path: Path, as_json: bool) -> int:
    status = asyncio.run(probe_daemon(socket_path))
    if status.running:
        with AgentClient.connect(socket_path, auto_start=False) as client:
            response = client.info()
    else:
        with AgentClient.in_process() as client:
            response = client.info()
    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _handle_daemon(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "daemon_command", None)
    if subcmd == "start":
        status = asyncio.run(spawn_daemon_process(socket_path))
        sys.stdout.write(f"{format_daemon_status(status, as_json=as_json)}\n")
        return 0
    if subcmd == "status":
        status = asyncio.run(probe_daemon(socket_path))
        sys.stdout.write(f"{format_daemon_status(status, as_json=as_json)}\n")
        return 0
    if subcmd == "stop":
        status = asyncio.run(probe_daemon(socket_path))
        if not status.running:
            sys.stdout.write(f"{format_daemon_status(status, as_json=as_json)}\n")
            return 0
        with AgentClient.connect(socket_path, auto_start=False) as client:
            response = client.execute("daemon.shutdown", session_id=None)
        sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
        return 0 if response.ok else 1

    build_parser().parse_args(["daemon", "--help"])
    return 0


def _build_session_config(args: argparse.Namespace) -> SessionConfig:
    if args.mode is not None:
        mode = SessionMode(args.mode)
    elif args.cdp_url:
        mode = SessionMode.CDP
    elif args.profile:
        mode = SessionMode.LAUNCH_ISOLATED
    else:
        mode = SessionMode.LAUNCH_SHARED
    return SessionConfig(
        mode=mode,
        cdp_url=args.cdp_url,
        user_data_dir=args.profile,
        headless=args.headless,
    )


def _handle_session(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "session_command", None)
    if subcmd is None:
        build_parser().parse_args(["session", "--help"])
        return 0

    with AgentClient.connect(socket_path, auto_start=True) as client:
        if subcmd == "create":
            response = client.create_session(args.session, config=_build_session_config(args))
        elif subcmd == "list":
            response = client.list_sessions()
        elif subcmd == "info":
            response = client.session_info(args.session)
        else:
            response = client.close_session(args.session)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _handle_tab(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "tab_command", None)
    if subcmd is None:
        build_parser().parse_args(["tab", "--help"])
        return 0

    with AgentClient.connect(socket_path, auto_start=True) as client:
        if subcmd == "list":
            response = client.list_tabs(session_id=args.session)
        elif subcmd == "create":
            response = client.create_tab(
                args.url,
                activate=args.activate,
                session_id=args.session,
            )
        elif subcmd == "switch":
            response = client.switch_tab(args.tab_id, session_id=args.session)
        else:
            response = client.close_tab(args.tab_id, session_id=args.session)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _parse_cdp_params(raw_params: str | None) -> dict[str, object] | None:
    if raw_params is None:
        return None
    try:
        parsed = json.loads(raw_params)
    except json.JSONDecodeError as exc:
        raise CloakBrowserUseError(
            ErrorCode.INVALID_REQUEST,
            f"Invalid JSON for --params: {exc}",
        ) from exc
    if not isinstance(parsed, dict):
        msg = "--params must decode to a JSON object."
        raise CloakBrowserUseError(ErrorCode.INVALID_REQUEST, msg)
    return dict(parsed)


def _resolve_cli_target(
    args: argparse.Namespace,
    *,
    required: bool,
    allow_coordinates: bool,
) -> ElementTarget | None:
    pos_target = getattr(args, "target", None)
    flag_ref = getattr(args, "ref", None)
    flag_selector = getattr(args, "selector", None)
    flag_x = getattr(args, "x", None)
    flag_y = getattr(args, "y", None)

    has_explicit = any(val is not None for val in (flag_ref, flag_selector, flag_x, flag_y))
    if pos_target is not None and has_explicit:
        msg = "Do not combine positional/--target with --ref, --selector, --x, or --y."
        raise InvalidRequestError(msg, details={"field": "target"})

    if pos_target is not None:
        target = ElementTarget.parse_cli_target(pos_target)
    else:
        target = ElementTarget(
            ref=flag_ref,
            selector=flag_selector,
            x=flag_x,
            y=flag_y,
        )

    if required:
        target.require_target(allow_coordinates=allow_coordinates)
        return target
    if target.is_empty:
        return None
    target.require_target(allow_coordinates=allow_coordinates)
    return target


def _resolve_fill_args(args: argparse.Namespace) -> FillOptions:
    operands = list(args.operands)
    has_flag_target = args.ref is not None or args.selector is not None
    if has_flag_target:
        if len(operands) != 1:
            msg = "Pass exactly one <text> argument when --ref or --selector is specified."
            raise InvalidRequestError(msg, details={"field": "text"})
        target = ElementTarget(ref=args.ref, selector=args.selector)
        text = operands[0]
    else:
        if len(operands) != _FILL_PAIR_ARG_COUNT:
            msg = "Specify `<target> <text>`, or pass --ref/--selector with `<text>`."
            raise InvalidRequestError(msg, details={"field": "target"})
        target = ElementTarget.parse_cli_target(operands[0])
        text = operands[1]

    return FillOptions(
        target=target,
        text=text,
        clear=args.clear,
        submit=args.submit,
        force=args.force,
        timeout_ms=args.timeout_ms,
    )


def _call_page_inspection(
    client: AgentClient,
    subcmd: str,
    args: argparse.Namespace,
) -> ActionResponse:
    if subcmd == "info":
        return client.page_info(session_id=args.session)
    if subcmd == "goto":
        return client.goto(args.url, session_id=args.session)
    if subcmd == "state":
        return client.page_state(session_id=args.session)
    if subcmd == "dom":
        dom_opts = DomSnapshotOptions(
            output_format=DomFormat(args.format),
            selector=args.selector,
            max_depth=args.max_depth,
            max_nodes=args.max_nodes,
            max_chars=args.max_chars,
            pierce_shadow=args.pierce_shadow,
            include_attributes=args.include_attributes,
            assign_refs=args.assign_refs,
        )
        return client.page_dom(dom_opts, session_id=args.session)
    ax_opts = AxTreeOptions(
        compact=args.compact,
        interactive_only=args.interactive_only,
        max_depth=args.max_depth,
        max_nodes=args.max_nodes,
        frame_id=args.frame_id,
        raw=args.raw,
        assign_refs=args.assign_refs,
    )
    return client.page_axtree(ax_opts, session_id=args.session)


def _call_page_click(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=True)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    return client.page_click(
        ClickOptions(
            target=target,
            button=MouseButton(args.button),
            click_count=args.click_count,
            modifiers=tuple(args.modifiers),
            force=args.force,
            timeout_ms=args.timeout_ms,
        ),
        session_id=args.session,
    )


def _call_page_hover(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=True)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    return client.page_hover(
        HoverOptions(target=target, force=args.force, timeout_ms=args.timeout_ms),
        session_id=args.session,
    )


def _call_page_scroll(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=False, allow_coordinates=True)
    direction = ScrollDirection(args.direction) if args.direction is not None else None
    return client.page_scroll(
        ScrollOptions(
            target=target,
            direction=direction,
            amount=args.amount,
            delta_x=args.delta_x,
            delta_y=args.delta_y,
            to_top=args.to_top,
            to_bottom=args.to_bottom,
        ),
        session_id=args.session,
    )


def _call_page_select(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=False)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    return client.page_select(
        SelectOptions(
            target=target,
            values=tuple(args.values),
            labels=tuple(args.labels),
            indexes=tuple(args.indexes),
            timeout_ms=args.timeout_ms,
        ),
        session_id=args.session,
    )


def _call_page_check(
    client: AgentClient,
    args: argparse.Namespace,
    *,
    checked: bool,
) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=False)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    opts = CheckOptions(
        target=target,
        checked=checked,
        force=args.force,
        timeout_ms=args.timeout_ms,
    )
    if checked:
        return client.page_check(opts, session_id=args.session)
    return client.page_uncheck(opts, session_id=args.session)


def _call_page_screenshot(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=False, allow_coordinates=False)
    opts = ScreenshotOptions(
        target=target,
        path=args.path,
        full_page=args.full_page,
        image_format=ScreenshotFormat(args.format),
        quality=args.quality,
        include_base64=args.include_base64,
        timeout_ms=args.timeout_ms,
    )
    return client.page_screenshot(opts, session_id=args.session)


def _call_page_upload(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    operands = list(args.operands)
    has_flag = args.ref is not None or args.selector is not None
    if has_flag:
        target = ElementTarget(ref=args.ref, selector=args.selector)
        files = tuple(operands)
    else:
        if len(operands) < _UPLOAD_PAIR_MIN_ARGS:
            msg = "Specify `<target> <file>...`, or pass --ref/--selector with `<file>...`."
            raise InvalidRequestError(msg, details={"field": "files"})
        target = ElementTarget.parse_cli_target(operands[0])
        files = tuple(operands[1:])
    opts = UploadOptions(target=target, files=files, timeout_ms=args.timeout_ms)
    return client.page_upload(opts, session_id=args.session)


def _resolve_prefixed_cli_target(args: argparse.Namespace, prefix: str) -> ElementTarget:
    pos_val = getattr(args, prefix, None)
    flag_ref = getattr(args, f"{prefix}_ref", None)
    flag_selector = getattr(args, f"{prefix}_selector", None)
    flag_x = getattr(args, f"{prefix}_x", None)
    flag_y = getattr(args, f"{prefix}_y", None)
    has_explicit = any(val is not None for val in (flag_ref, flag_selector, flag_x, flag_y))
    if pos_val is not None and has_explicit:
        msg = (
            f"Do not combine positional {prefix} with "
            f"--{prefix}-ref/--{prefix}-selector/--{prefix}-x/--{prefix}-y."
        )
        raise InvalidRequestError(msg, details={"field": prefix})
    if pos_val is not None:
        target = ElementTarget.parse_cli_target(pos_val)
    else:
        target = ElementTarget(ref=flag_ref, selector=flag_selector, x=flag_x, y=flag_y)
    target.require_target(allow_coordinates=True)
    return target


def _call_page_drag(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    source = _resolve_prefixed_cli_target(args, "source")
    target = _resolve_prefixed_cli_target(args, "target")
    opts = DragOptions(
        source=source,
        target=target,
        steps=args.steps,
        timeout_ms=args.timeout_ms,
    )
    return client.page_drag(opts, session_id=args.session)


def _resolve_eval_source(args: argparse.Namespace) -> str:
    sources = sum(
        [
            args.expression is not None,
            args.file is not None,
            bool(args.stdin),
        ]
    )
    if sources != 1:
        msg = "Specify exactly one of inline expression, --file, or --stdin."
        raise InvalidRequestError(msg, details={"field": "expression"})

    if args.file is not None:
        file_path: Path = args.file
        if not file_path.exists() or not file_path.is_file():
            msg = f"JavaScript file not found: {file_path}"
            raise InvalidRequestError(msg, details={"field": "file"})
        source = file_path.read_text(encoding="utf-8")
    elif args.stdin:
        source = sys.stdin.read()
    else:
        source = str(args.expression)

    if not source.strip():
        msg = "JavaScript source must not be empty."
        raise InvalidRequestError(msg, details={"field": "expression"})
    return source


def _call_page_eval(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    expression = _resolve_eval_source(args)
    has_arg = args.arg is not None
    arg: object = None
    if has_arg:
        try:
            arg = json.loads(args.arg)
        except json.JSONDecodeError as exc:
            msg = f"Invalid JSON for --arg: {exc}"
            raise InvalidRequestError(msg, details={"field": "arg"}) from exc
    target = _resolve_cli_target(args, required=False, allow_coordinates=False)
    opts = EvalOptions(
        expression=expression,
        arg=arg,
        has_arg=has_arg,
        target=target,
        await_promise=args.await_promise,
        timeout_ms=args.timeout_ms,
    )
    return client.page_eval(opts, session_id=args.session)


def _page_dispatch_table() -> dict[
    str,
    Callable[[AgentClient, argparse.Namespace], ActionResponse],
]:
    return {
        "click": _call_page_click,
        "hover": _call_page_hover,
        "scroll": _call_page_scroll,
        "fill": lambda client, args: client.page_fill(
            _resolve_fill_args(args),
            session_id=args.session,
        ),
        "type": lambda client, args: client.page_type(
            TypeOptions(
                text=args.text,
                target=_resolve_cli_target(args, required=False, allow_coordinates=False),
                clear=args.clear,
                submit=args.submit,
                delay_ms=args.delay_ms,
                timeout_ms=args.timeout_ms,
            ),
            session_id=args.session,
        ),
        "press": lambda client, args: client.page_press(
            PressOptions(
                key=args.key,
                target=_resolve_cli_target(args, required=False, allow_coordinates=False),
                timeout_ms=args.timeout_ms,
            ),
            session_id=args.session,
        ),
        "select": _call_page_select,
        "check": lambda client, args: _call_page_check(client, args, checked=True),
        "uncheck": lambda client, args: _call_page_check(client, args, checked=False),
        "back": lambda client, args: client.page_back(session_id=args.session),
        "forward": lambda client, args: client.page_forward(session_id=args.session),
        "reload": lambda client, args: client.page_reload(session_id=args.session),
        "wait": lambda client, args: client.page_wait(
            WaitOptions(
                duration_ms=args.ms,
                selector=args.selector,
                state=WaitState(args.state),
                text=args.text,
                url=args.url,
                load_state=LoadState(args.load_state) if args.load_state else None,
                timeout_ms=args.timeout_ms,
            ),
            session_id=args.session,
        ),
        "screenshot": _call_page_screenshot,
        "upload": _call_page_upload,
        "drag": _call_page_drag,
        "dialog": lambda client, args: client.page_dialog(
            DialogOptions(
                action=DialogAction(args.dialog_action),
                prompt_text=args.prompt_text,
                persistent=args.persistent,
                arm=args.arm,
            ),
            session_id=args.session,
        ),
        "eval": _call_page_eval,
    }


def _handle_page(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "page_command", None)
    if subcmd is None:
        build_parser().parse_args(["page", "--help"])
        return 0

    handlers = _page_dispatch_table()
    with AgentClient.connect(socket_path, auto_start=True) as client:
        handler = handlers.get(subcmd)
        if handler is not None:
            response = handler(client, args)
        else:
            response = _call_page_inspection(client, subcmd, args)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _handle_page_or_cdp(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    with AgentClient.connect(socket_path, auto_start=True) as client:
        if args.command == "goto":
            response = client.goto(args.url, session_id=args.session)
        elif args.command == "page-info":
            response = client.page_info(session_id=args.session)
        else:
            cdp_params = _parse_cdp_params(args.params)
            response = client.send_cdp(args.method, cdp_params, session_id=args.session)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _dispatch_command(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    if args.command == "info":
        return _handle_info(socket_path=socket_path, as_json=as_json)
    if args.command == "daemon":
        return _handle_daemon(args, socket_path=socket_path, as_json=as_json)
    if args.command == "session":
        return _handle_session(args, socket_path=socket_path, as_json=as_json)
    if args.command == "tab":
        return _handle_tab(args, socket_path=socket_path, as_json=as_json)
    if args.command == "page":
        return _handle_page(args, socket_path=socket_path, as_json=as_json)
    return _handle_page_or_cdp(args, socket_path=socket_path, as_json=as_json)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    socket_path: Path = getattr(args, "socket", default_socket_path())
    as_json = bool(getattr(args, "as_json", False))
    try:
        return _dispatch_command(args, socket_path=socket_path, as_json=as_json)
    except CloakBrowserUseError as exc:
        session_id = getattr(args, "session", None)
        return _write_error(args.command, exc, as_json=as_json, session_id=session_id)
