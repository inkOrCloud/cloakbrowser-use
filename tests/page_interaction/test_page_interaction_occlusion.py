# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for pre-click occlusion detection on ref-targeted interactions."""

from __future__ import annotations

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient
from cloakbrowser_use.protocol import (
    AxTreeOptions,
    CheckOptions,
    ClickOptions,
    ElementTarget,
    ErrorCode,
    HoverOptions,
)
from cloakbrowser_use.service import BrowserService

_SHORT_TIMEOUT_MS = 300
_COVERED_NODE_ID = 15  # backend node id behind ref e2 (search input) in the fake page
_CHECKBOX_NODE_ID = 17  # backend node id behind ref e4 (agree checkbox)
_CLICK_HIT_TESTS = 3


def _prepare(sess: object, driver: FakeBrowserDriver) -> object:
    sess.goto("https://occlusion.test")
    page = driver.connections[0].tab_page("t1")
    page.enable_form_ax_nodes()
    assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok
    return page


def test_click_on_covered_ref_fails_without_clicking() -> None:
    """A covered ref raises ELEMENT_NOT_ACTIONABLE and never reaches the mouse."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("occ-fail")
        page = _prepare(sess, driver)
        page.covered_nodes[_COVERED_NODE_ID] = "div#modal.overlay"
        resp = sess.page_click(
            ClickOptions(target=ElementTarget(ref="e2"), timeout_ms=_SHORT_TIMEOUT_MS)
        )
        hover = sess.page_hover(
            HoverOptions(target=ElementTarget(ref="e2"), timeout_ms=_SHORT_TIMEOUT_MS)
        )

    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code is ErrorCode.ELEMENT_NOT_ACTIONABLE
    assert resp.error.details is not None
    assert resp.error.details["covered_by"] == "div#modal.overlay"
    assert not hover.ok
    assert not any(event[0] == "click" for event in page.mouse.events)


def test_click_on_covered_ref_with_force_skips_check() -> None:
    """force=True clicks without running the hit test."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("occ-force")
        page = _prepare(sess, driver)
        page.covered_nodes[_COVERED_NODE_ID] = "div#modal"
        resp = sess.page_click(
            ClickOptions(target=ElementTarget(ref="e2"), force=True, timeout_ms=_SHORT_TIMEOUT_MS)
        )

    assert resp.ok
    assert page.hit_test_calls == []
    assert any(event[0] == "click" for event in page.mouse.events)


def test_transient_cover_is_waited_out() -> None:
    """A cover that disappears within the timeout does not fail the action."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("occ-transient")
        page = _prepare(sess, driver)
        page.covered_nodes[_COVERED_NODE_ID] = "div.spinner"
        page.cover_checks_left[_COVERED_NODE_ID] = 2
        click = sess.page_click(ClickOptions(target=ElementTarget(ref="e2")))
        page.covered_nodes[_CHECKBOX_NODE_ID] = "div.spinner"
        page.cover_checks_left[_CHECKBOX_NODE_ID] = 1
        check = sess.page_check(CheckOptions(target=ElementTarget(ref="e4")))

    assert click.ok
    assert page.hit_test_calls.count(_COVERED_NODE_ID) == _CLICK_HIT_TESTS
    assert check.ok
