# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: page state, DOM, and accessibility snapshots plus ref-driven interaction."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import evaluate, expect_ok, find_node, ref_of

from cloakbrowser_use.protocol import (
    AxTreeOptions,
    ClickOptions,
    DomFormat,
    DomSnapshotOptions,
    ElementTarget,
    FillOptions,
)

if TYPE_CHECKING:
    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import SessionProxy


def test_page_state_reports_document_and_frames(sess: SessionProxy, site: FixtureServer) -> None:
    """page.state exposes readiness, viewport, scroll, and the frame tree."""
    expect_ok(sess.goto(site.url("inspect.html")))
    state = expect_ok(sess.page_state())
    assert state["ready_state"] == "complete"
    assert state["lang"] == "en"
    assert state["title"] == "CBU Inspect"
    assert state["viewport"]["width"] > 0
    assert state["scroll"]["at_top"] is True
    frames = state["frames"]
    assert [frame["is_main"] for frame in frames].count(True) == 1
    child = next(frame for frame in frames if not frame["is_main"])
    assert child["name"] == "child"


def test_axtree_assigns_refs_to_interactive_nodes(sess: SessionProxy, site: FixtureServer) -> None:
    """The accessibility snapshot labels roles/names and assigns e-refs."""
    expect_ok(sess.goto(site.url("inspect.html")))
    snap = expect_ok(sess.page_axtree())
    assert snap["ref_count"] > 0
    root = snap["root"]
    heading = find_node(root, role="heading", name="Inspect Page")
    assert heading is not None
    assert heading["ref"].startswith("e")
    assert find_node(root, role="button", name="Plain Button") is not None
    assert find_node(root, role="textbox", name="Email address") is not None


def test_axtree_interactive_only_prunes_static_nodes(
    sess: SessionProxy, site: FixtureServer
) -> None:
    """interactive_only keeps controls and drops headings."""
    expect_ok(sess.goto(site.url("inspect.html")))
    snap = expect_ok(sess.page_axtree(AxTreeOptions(interactive_only=True)))
    root = snap["root"]
    assert find_node(root, role="button", name="Plain Button") is not None
    assert find_node(root, role="heading") is None


def test_axtree_refs_drive_fill_and_click(sess: SessionProxy, site: FixtureServer) -> None:
    """Refs from a snapshot can be used directly as action targets."""
    expect_ok(sess.goto(site.url("inspect.html")))
    snap = expect_ok(sess.page_axtree(AxTreeOptions(interactive_only=True)))
    email_ref = ref_of(snap, role="textbox", name="Email address")
    button_ref = ref_of(snap, role="button", name="Plain Button")

    expect_ok(sess.page_fill(FillOptions(target=ElementTarget(ref=email_ref), text="a@b.co")))
    assert evaluate(sess, "document.getElementById('email').value") == "a@b.co"

    evaluate(sess, "document.getElementById('plain').onclick = () => { document.title = 'ok'; }")
    expect_ok(sess.page_click(ClickOptions(target=ElementTarget(ref=button_ref))))
    assert evaluate(sess, "document.title") == "ok"


def test_dom_tree_contains_attributes_and_refs(sess: SessionProxy, site: FixtureServer) -> None:
    """DOM tree snapshots expose tags, attributes, text, and refs."""
    expect_ok(sess.goto(site.url("index.html")))
    snap = expect_ok(sess.page_dom())
    root = snap["root"]
    assert root["tag"] == "html"
    heading = find_node(root, tag="h1")
    assert heading is not None
    assert heading["text"] == "CloakBrowser Use Fixture"
    assert heading["attributes"]["id"] == "heading"
    assert snap["truncated"] is False


def test_dom_selector_scopes_snapshot(sess: SessionProxy, site: FixtureServer) -> None:
    """A selector limits the snapshot root to the matched subtree."""
    expect_ok(sess.goto(site.url("index.html")))
    snap = expect_ok(sess.page_dom(DomSnapshotOptions(selector="#intro")))
    assert snap["root"]["tag"] == "p"
    assert snap["root"]["text"] == "Hello E2E"


def test_dom_text_and_html_formats(sess: SessionProxy, site: FixtureServer) -> None:
    """Text and html output formats render the page as strings."""
    expect_ok(sess.goto(site.url("index.html")))
    text = expect_ok(sess.page_dom(DomSnapshotOptions(output_format=DomFormat.TEXT)))
    assert "Hello E2E" in str(text["text"])
    html = expect_ok(sess.page_dom(DomSnapshotOptions(output_format=DomFormat.HTML)))
    assert 'id="intro"' in str(html["html"])


def test_dom_pierces_open_shadow_root_and_ref_click_works(
    sess: SessionProxy, site: FixtureServer
) -> None:
    """Shadow DOM content is visible to snapshots and clickable by ref."""
    expect_ok(sess.goto(site.url("inspect.html")))
    snap = expect_ok(sess.page_dom(DomSnapshotOptions(pierce_shadow=True)))
    shadow_ref = ref_of(snap, tag="button", text="Shadow Button")
    expect_ok(sess.page_click(ClickOptions(target=ElementTarget(ref=shadow_ref))))
    assert evaluate(sess, "document.title") == "shadow-clicked"


def test_dom_without_shadow_piercing_hides_shadow_button(
    sess: SessionProxy, site: FixtureServer
) -> None:
    """pierce_shadow=False leaves shadow content out of the tree."""
    expect_ok(sess.goto(site.url("inspect.html")))
    snap = expect_ok(sess.page_dom(DomSnapshotOptions(pierce_shadow=False)))
    assert find_node(snap["root"], tag="button", text="Shadow Button") is None
