# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: humanized pointer actions, scrolling, drag-and-drop, and occlusion detection."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import (
    SHORT_TIMEOUT_MS,
    element_text,
    evaluate,
    eventually,
    expect_ok,
    ref,
    ref_of,
    sel,
)

from cloakbrowser_use.protocol import (
    AxTreeOptions,
    ClickOptions,
    DragOptions,
    ElementTarget,
    ErrorCode,
    HoverOptions,
    MouseButton,
    ScrollOptions,
)

if TYPE_CHECKING:
    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import SessionProxy

_COVERED_BUTTON_NAME = "Covered"
MIN_PATH_MOVES = 2
DEFAULT_DRAG_STEPS = 12


def _log(sess: SessionProxy) -> str:
    return str(element_text(sess, "#log"))


def _events(sess: SessionProxy, *kinds: str) -> list[str]:
    """Return logged events of the given kinds (ignoring incidental hover noise).

    The humanized cursor travels a path, so it may cross unrelated hover targets.
    """
    entries = [entry for entry in _log(sess).split(";") if entry]
    return [entry for entry in entries if entry.split(":")[0] in kinds]


def test_single_click_dispatches_click_event(humanized: SessionProxy, site: FixtureServer) -> None:
    """A humanized click reaches the page as exactly one left click."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    expect_ok(humanized.page_click(ClickOptions(target=sel("#target"))))
    assert _events(humanized, "click", "dblclick", "contextmenu") == ["click:1:0"]


def test_double_and_right_click(humanized: SessionProxy, site: FixtureServer) -> None:
    """click_count=2 and the right button produce dblclick/contextmenu events."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    expect_ok(humanized.page_click(ClickOptions(target=sel("#target"), click_count=2)))
    expect_ok(humanized.page_click(ClickOptions(target=sel("#target"), button=MouseButton.RIGHT)))
    log = _log(humanized)
    assert "dblclick;" in log
    assert log.endswith("contextmenu;")


def test_click_by_ref_and_by_coordinates(humanized: SessionProxy, site: FixtureServer) -> None:
    """Refs and raw viewport coordinates both hit the intended element."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    snap = expect_ok(humanized.page_axtree(AxTreeOptions(interactive_only=True)))
    target_ref = ref_of(snap, role="button", name="Target")
    expect_ok(humanized.page_click(ClickOptions(target=ref(target_ref))))
    rect = evaluate(
        humanized,
        "(() => { const r = document.getElementById('target').getBoundingClientRect();"
        " return [r.x + r.width / 2, r.y + r.height / 2]; })()",
    )
    assert isinstance(rect, list)
    x, y = rect
    expect_ok(humanized.page_click(ClickOptions(target=ElementTarget(x=x, y=y))))
    assert _events(humanized, "click") == ["click:1:0", "click:1:0"]


def test_hover_triggers_mouseenter(humanized: SessionProxy, site: FixtureServer) -> None:
    """Hover moves the pointer over the element without clicking."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    expect_ok(humanized.page_hover(HoverOptions(target=sel("#hover-zone"))))
    assert "hover" in _events(humanized, "hover", "click")
    assert _events(humanized, "click") == []


def test_humanized_pointer_emits_intermediate_moves(
    humanized: SessionProxy, site: FixtureServer
) -> None:
    """The humanize layer travels a path instead of teleporting the cursor."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    evaluate(
        humanized,
        "window.moves = 0; document.addEventListener('mousemove', () => { window.moves += 1; })",
    )
    expect_ok(humanized.page_click(ClickOptions(target=sel("#bottom"))))
    assert int(evaluate(humanized, "window.moves")) > MIN_PATH_MOVES


def test_drag_moves_between_elements(humanized: SessionProxy, site: FixtureServer) -> None:
    """Drag presses on the source and releases over the destination."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    data = expect_ok(
        humanized.page_drag(DragOptions(source=sel("#drag-src"), target=sel("#drop-zone")))
    )
    assert data["steps"] == DEFAULT_DRAG_STEPS
    assert _log(humanized) == "down;dropped;"


def test_covered_ref_is_rejected_before_clicking(
    humanized: SessionProxy, site: FixtureServer
) -> None:
    """A ref hidden under an overlay yields ELEMENT_NOT_ACTIONABLE and no click."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    snap = expect_ok(humanized.page_dom())
    covered = ref_of(snap, tag="button", text=_COVERED_BUTTON_NAME)
    resp = humanized.page_click(ClickOptions(target=ref(covered), timeout_ms=SHORT_TIMEOUT_MS))
    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code is ErrorCode.ELEMENT_NOT_ACTIONABLE
    assert resp.error.details is not None
    assert "overlay" in str(resp.error.details["covered_by"])
    assert "covered-click" not in _log(humanized)


def test_force_click_ignores_cover(humanized: SessionProxy, site: FixtureServer) -> None:
    """force=True skips the hit test, so the overlay swallows the click."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    snap = expect_ok(humanized.page_dom())
    covered = ref_of(snap, tag="button", text=_COVERED_BUTTON_NAME)
    expect_ok(
        humanized.page_click(
            ClickOptions(target=ref(covered), force=True, timeout_ms=SHORT_TIMEOUT_MS)
        )
    )
    assert "covered-click" not in _log(humanized)


def test_scroll_directions_and_extremes(humanized: SessionProxy, site: FixtureServer) -> None:
    """Scrolling by amount, to bottom, and back to top moves the real viewport."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    expect_ok(humanized.page_scroll(ScrollOptions(direction="down", amount=300)))
    assert eventually(humanized, "window.scrollY > 0")
    expect_ok(humanized.page_scroll(ScrollOptions(to_bottom=True)))
    assert eventually(
        humanized,
        "window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 1",
    )
    expect_ok(humanized.page_scroll(ScrollOptions(to_top=True)))
    assert eventually(humanized, "window.scrollY === 0")


def test_scroll_target_into_view_and_click(humanized: SessionProxy, site: FixtureServer) -> None:
    """Scrolling to an off-screen element makes it clickable."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    expect_ok(humanized.page_scroll(ScrollOptions(target=sel("#bottom"))))
    assert eventually(humanized, "window.scrollY > 0")
    expect_ok(humanized.page_click(ClickOptions(target=sel("#bottom"))))
    assert _events(humanized, "bottom-click") == ["bottom-click"]


def test_scroll_inner_container(humanized: SessionProxy, site: FixtureServer) -> None:
    """Scrolling a target container moves it rather than the page."""
    expect_ok(humanized.goto(site.url("pointer.html")))
    expect_ok(
        humanized.page_scroll(ScrollOptions(target=sel("#scroller"), direction="down", amount=120))
    )
    assert eventually(humanized, "document.getElementById('scroller').scrollTop > 0")
    assert evaluate(humanized, "window.scrollY") == 0
