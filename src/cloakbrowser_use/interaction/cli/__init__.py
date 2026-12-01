# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Agent-friendly CLI entrypoint for cloakbrowser-use."""

from __future__ import annotations

from cloakbrowser_use.interaction.cli.constants import (
    _FILL_PAIR_ARG_COUNT,
    _UPLOAD_PAIR_MIN_ARGS,
    PACKAGE_NAME,
    PACKAGE_VERSION,
)
from cloakbrowser_use.interaction.cli.errors import _write_error
from cloakbrowser_use.interaction.cli.handlers.calls import (
    _call_page_check,
    _call_page_click,
    _call_page_hover,
    _call_page_inspection,
    _call_page_screenshot,
    _call_page_scroll,
    _call_page_select,
)
from cloakbrowser_use.interaction.cli.handlers.calls_advanced import (
    _call_page_drag,
    _call_page_eval,
    _call_page_upload,
)
from cloakbrowser_use.interaction.cli.handlers.management import (
    _build_session_config,
    _handle_daemon,
    _handle_info,
    _handle_session,
    _handle_tab,
)
from cloakbrowser_use.interaction.cli.handlers.page import (
    _handle_page,
    _handle_page_or_cdp,
    _page_dispatch_table,
)
from cloakbrowser_use.interaction.cli.handlers.targets import (
    _parse_cdp_params,
    _resolve_cli_target,
    _resolve_eval_source,
    _resolve_fill_args,
    _resolve_prefixed_cli_target,
)
from cloakbrowser_use.interaction.cli.main import _dispatch_command, main
from cloakbrowser_use.interaction.cli.parsers import (
    _add_daemon_parser,
    _add_page_advanced_parsers,
    _add_page_input_parsers,
    _add_page_nav_wait_parsers,
    _add_page_parser,
    _add_page_pointer_parsers,
    _add_session_parser,
    _add_tab_parser,
    _add_target_options,
    _common_options_parser,
    build_parser,
)

__all__ = [
    "PACKAGE_NAME",
    "PACKAGE_VERSION",
    "_FILL_PAIR_ARG_COUNT",
    "_UPLOAD_PAIR_MIN_ARGS",
    "_add_daemon_parser",
    "_add_page_advanced_parsers",
    "_add_page_input_parsers",
    "_add_page_nav_wait_parsers",
    "_add_page_parser",
    "_add_page_pointer_parsers",
    "_add_session_parser",
    "_add_tab_parser",
    "_add_target_options",
    "_build_session_config",
    "_call_page_check",
    "_call_page_click",
    "_call_page_drag",
    "_call_page_eval",
    "_call_page_hover",
    "_call_page_inspection",
    "_call_page_screenshot",
    "_call_page_scroll",
    "_call_page_select",
    "_call_page_upload",
    "_common_options_parser",
    "_dispatch_command",
    "_handle_daemon",
    "_handle_info",
    "_handle_page",
    "_handle_page_or_cdp",
    "_handle_session",
    "_handle_tab",
    "_page_dispatch_table",
    "_parse_cdp_params",
    "_resolve_cli_target",
    "_resolve_eval_source",
    "_resolve_fill_args",
    "_resolve_prefixed_cli_target",
    "_write_error",
    "build_parser",
    "main",
]
