# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for ref/selector click, hover, fill, type, press, select, check, and scroll."""

from __future__ import annotations

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient
from cloakbrowser_use.protocol import (
    AxTreeOptions,
    CheckOptions,
    ClickOptions,
    ElementTarget,
    FillOptions,
    HoverOptions,
    MouseButton,
    PressOptions,
    ScrollDirection,
    ScrollOptions,
    SelectOptions,
    TypeOptions,
)
from cloakbrowser_use.service import BrowserService

_CLICK_X = 320.0
_CLICK_Y = 180.0
_HOVER_X = 45.0
_HOVER_Y = 75.0
_SCROLL_STEP = 300


def test_ref_based_click_hover_fill_type_and_press() -> None:
    """Verify ref-based pointer, fill, type, press actions and zero Runtime.enable calls."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("interact")
        sess.goto("https://app.test")
        page = driver.connections[0].tab_page("t1")
        page.enable_form_ax_nodes()
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        click_resp = sess.page_click(
            ClickOptions(
                target=ElementTarget(ref="e1"),
                button=MouseButton.RIGHT,
                click_count=2,
                modifiers=("Control",),
            )
        )
        hover_resp = sess.page_hover(HoverOptions(target=ElementTarget(ref="@e1")))
        fill_resp = sess.page_fill(
            FillOptions(target=ElementTarget(ref="e2"), text="hello", submit=True)
        )
        type_resp = sess.page_type(TypeOptions(text=" world"))
        press_resp = sess.page_press(PressOptions(key="Escape", target=ElementTarget(ref="e2")))

    assert click_resp.ok
    assert click_resp.data is not None
    assert click_resp.data["target"]["ref"] == "e1"
    assert hover_resp.ok
    assert fill_resp.ok
    assert fill_resp.data is not None
    assert fill_resp.data["submitted"] is True
    assert type_resp.ok
    assert press_resp.ok
    assert page.input_values[15] == "hello world"
    assert page.submitted_count == 1
    assert not any(method == "Runtime.enable" for method, _ in driver.connections[0].cdp_calls)


def test_ref_select_check_uncheck_and_scroll() -> None:
    """Verify ref-based select, idempotent check/uncheck, and scroll operations."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("forms")
        sess.goto("https://forms.test")
        page = driver.connections[0].tab_page("t1")
        page.enable_form_ax_nodes()
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        sel_resp = sess.page_select(
            SelectOptions(target=ElementTarget(ref="e3"), labels=("Beijing",))
        )
        chk1 = sess.page_check(CheckOptions(target=ElementTarget(ref="e4")))
        chk2 = sess.page_check(CheckOptions(target=ElementTarget(ref="e4")))
        unchk = sess.page_uncheck(CheckOptions(target=ElementTarget(ref="e4")))
        sc_down = sess.page_scroll(
            ScrollOptions(direction=ScrollDirection.DOWN, amount=_SCROLL_STEP)
        )
        sc_top = sess.page_scroll(ScrollOptions(to_top=True))
        sc_bottom = sess.page_scroll(ScrollOptions(to_bottom=True))
        sc_into = sess.page_scroll(ScrollOptions(target=ElementTarget(ref="e3")))

    assert sel_resp.ok
    assert sel_resp.data is not None
    assert sel_resp.data["selected"] == ["cn"]
    assert chk1.data is not None
    assert chk1.data["checked"] is True
    assert chk1.data["changed"] is True
    assert chk2.data is not None
    assert chk2.data["checked"] is True
    assert chk2.data["changed"] is False
    assert unchk.data is not None
    assert unchk.data["checked"] is False
    assert unchk.data["changed"] is True
    assert sc_down.ok
    assert sc_top.data is not None
    assert sc_top.data["scroll"]["at_top"] is True
    assert sc_bottom.data is not None
    assert sc_bottom.data["scroll"]["at_bottom"] is True
    assert sc_into.data is not None
    assert sc_into.data["target"]["ref"] == "e3"


def test_selector_coordinates_and_stability_retry() -> None:
    """Verify selector path, coordinate clicks/hovers, and ElementNotStableError retry."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("sel-coord")
        sess.goto("https://coord.test")
        page = driver.connections[0].tab_page("t1")
        page.fail_unstable_count = 1

        click_sel = sess.page_click(
            ClickOptions(target=ElementTarget(selector="#submit-btn"), click_count=2)
        )
        coord_click = sess.page_click(ClickOptions(target=ElementTarget(x=_CLICK_X, y=_CLICK_Y)))
        coord_hover = sess.page_hover(HoverOptions(target=ElementTarget(x=_HOVER_X, y=_HOVER_Y)))
        sel_fill = sess.page_fill(
            FillOptions(target=ElementTarget(selector="#search"), text="playwright")
        )
        sel_select = sess.page_select(
            SelectOptions(target=ElementTarget(selector="#country"), indexes=(2,))
        )

    assert click_sel.ok
    assert len(page.selector_clicks) == 1
    assert coord_click.ok
    assert ("click", {"x": _CLICK_X, "y": _CLICK_Y, "button": "left", "click_count": 1}) in (
        page.mouse.events
    )
    assert coord_hover.ok
    assert page.hover_point == (_HOVER_X, _HOVER_Y)
    assert sel_fill.ok
    assert page.input_values[15] == "playwright"
    assert sel_select.data is not None
    assert sel_select.data["selected"] == ["jp"]
