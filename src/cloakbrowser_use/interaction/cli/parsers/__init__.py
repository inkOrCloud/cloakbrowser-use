# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI argparse construction."""

from __future__ import annotations

from cloakbrowser_use.interaction.cli.parsers.advanced import _add_page_advanced_parsers
from cloakbrowser_use.interaction.cli.parsers.builder import build_parser
from cloakbrowser_use.interaction.cli.parsers.common import (
    _add_target_options,
    _common_options_parser,
)
from cloakbrowser_use.interaction.cli.parsers.input import _add_page_input_parsers
from cloakbrowser_use.interaction.cli.parsers.management import (
    _add_daemon_parser,
    _add_session_parser,
    _add_tab_parser,
)
from cloakbrowser_use.interaction.cli.parsers.nav_wait import _add_page_nav_wait_parsers
from cloakbrowser_use.interaction.cli.parsers.page import _add_page_parser
from cloakbrowser_use.interaction.cli.parsers.pointer import _add_page_pointer_parsers

__all__ = [
    "_add_daemon_parser",
    "_add_page_advanced_parsers",
    "_add_page_input_parsers",
    "_add_page_nav_wait_parsers",
    "_add_page_parser",
    "_add_page_pointer_parsers",
    "_add_session_parser",
    "_add_tab_parser",
    "_add_target_options",
    "_common_options_parser",
    "build_parser",
]
