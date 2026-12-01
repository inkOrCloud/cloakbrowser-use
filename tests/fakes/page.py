# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Composed fake page used by fake connections."""

from __future__ import annotations

from tests.fakes.page_cdp import FakePageCdpMixin


class FakePage(FakePageCdpMixin):
    """Fake page tracking navigation history, DOM/AXTree snapshots, and interactions."""
