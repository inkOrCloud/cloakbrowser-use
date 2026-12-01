# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Composed fake browser connection."""

from __future__ import annotations

from tests.fakes.connection_tabs import FakeConnectionTabsMixin


class FakeBrowserConnection(FakeConnectionTabsMixin):
    """Fake persistent CDP connection supporting multi-tab state and page inspection."""
