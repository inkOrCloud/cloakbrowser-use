# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: form filling, keyboard input, selects, checkboxes, uploads, and submission."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import SHORT_TIMEOUT_MS, element_text, evaluate, expect_ok, sel

from cloakbrowser_use.protocol import (
    CheckOptions,
    ClickOptions,
    ErrorCode,
    FillOptions,
    PressOptions,
    SelectOptions,
    TypeOptions,
    UploadOptions,
    WaitOptions,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import SessionProxy


def _open_forms(sess: SessionProxy, site: FixtureServer) -> None:
    expect_ok(sess.goto(site.url("forms.html")))


def test_fill_replaces_existing_value_and_type_appends(
    sess: SessionProxy, site: FixtureServer
) -> None:
    """Fill clears by default while type appends keystrokes."""
    _open_forms(sess, site)
    expect_ok(sess.page_fill(FillOptions(target=sel("#name"), text="stale")))
    filled = expect_ok(sess.page_fill(FillOptions(target=sel("#name"), text="Ada")))
    assert filled["cleared"] is True
    assert evaluate(sess, "document.getElementById('name').value") == "Ada"

    typed = expect_ok(sess.page_type(TypeOptions(target=sel("#name"), text=" Lovelace")))
    assert typed["text_length"] == len(" Lovelace")
    assert evaluate(sess, "document.getElementById('name').value") == "Ada Lovelace"


def test_type_with_clear_overwrites(sess: SessionProxy, site: FixtureServer) -> None:
    """type(clear=True) discards the previous content first."""
    _open_forms(sess, site)
    expect_ok(sess.page_fill(FillOptions(target=sel("#bio"), text="first")))
    expect_ok(sess.page_type(TypeOptions(target=sel("#bio"), text="second", clear=True)))
    assert evaluate(sess, "document.getElementById('bio').value") == "second"


def test_press_dispatches_real_key_events(sess: SessionProxy, site: FixtureServer) -> None:
    """Press and type generate keydown events observable by the page."""
    _open_forms(sess, site)
    expect_ok(sess.page_type(TypeOptions(target=sel("#keys"), text="ab")))
    expect_ok(sess.page_press(PressOptions(key="Enter", target=sel("#keys"))))
    expect_ok(sess.page_press(PressOptions(key="ArrowLeft")))
    assert element_text(sess, "#keylog") == "a,b,Enter,ArrowLeft,"


def test_fill_with_submit_posts_the_form(sess: SessionProxy, site: FixtureServer) -> None:
    """fill(submit=True) presses Enter and the browser submits the form."""
    _open_forms(sess, site)
    expect_ok(sess.page_fill(FillOptions(target=sel("#name"), text="Grace", submit=True)))
    expect_ok(sess.page_wait(WaitOptions(selector="#result", timeout_ms=5_000)))
    posted = json.loads(str(element_text(sess, "#result")))
    assert posted["name"] == "Grace"


def test_select_by_value_label_and_index(sess: SessionProxy, site: FixtureServer) -> None:
    """Single and multi selects accept values, labels, and indexes."""
    _open_forms(sess, site)
    by_label = expect_ok(sess.page_select(SelectOptions(target=sel("#country"), labels=("China",))))
    assert by_label["selected"] == ["cn"]
    by_index = expect_ok(sess.page_select(SelectOptions(target=sel("#country"), indexes=(2,))))
    assert by_index["selected"] == ["jp"]
    multi = expect_ok(sess.page_select(SelectOptions(target=sel("#tags"), values=("a", "c"))))
    assert multi["selected"] == ["a", "c"]
    assert evaluate(sess, "document.getElementById('country').value") == "jp"


def test_check_and_uncheck_are_idempotent(sess: SessionProxy, site: FixtureServer) -> None:
    """check/uncheck only change state when required and report it."""
    _open_forms(sess, site)
    first = expect_ok(sess.page_check(CheckOptions(target=sel("#agree"))))
    assert (first["checked"], first["changed"]) == (True, True)
    again = expect_ok(sess.page_check(CheckOptions(target=sel("#agree"))))
    assert (again["checked"], again["changed"]) == (True, False)
    undone = expect_ok(sess.page_uncheck(CheckOptions(target=sel("#agree"))))
    assert (undone["checked"], undone["changed"]) == (False, True)
    assert evaluate(sess, "document.getElementById('agree').checked") is False


def test_radio_buttons_are_mutually_exclusive(sess: SessionProxy, site: FixtureServer) -> None:
    """Checking one radio unchecks its group siblings."""
    _open_forms(sess, site)
    expect_ok(sess.page_check(CheckOptions(target=sel("#plan-free"))))
    expect_ok(sess.page_check(CheckOptions(target=sel("#plan-pro"))))
    assert evaluate(sess, "document.getElementById('plan-free').checked") is False
    assert evaluate(sess, "document.getElementById('plan-pro').checked") is True


def test_full_form_submission_roundtrip(
    sess: SessionProxy, site: FixtureServer, tmp_path: Path
) -> None:
    """Every control type reaches the server with the expected payload."""
    resume = tmp_path / "resume.txt"
    resume.write_text("hello resume")
    _open_forms(sess, site)
    expect_ok(sess.page_fill(FillOptions(target=sel("#name"), text="Alan")))
    expect_ok(sess.page_fill(FillOptions(target=sel("#bio"), text="line1\nline2")))
    expect_ok(sess.page_select(SelectOptions(target=sel("#country"), values=("cn",))))
    expect_ok(sess.page_select(SelectOptions(target=sel("#tags"), values=("b", "c"))))
    expect_ok(sess.page_check(CheckOptions(target=sel("#agree"))))
    expect_ok(sess.page_check(CheckOptions(target=sel("#plan-pro"))))
    uploaded = expect_ok(
        sess.page_upload(UploadOptions(target=sel("#resume"), files=(str(resume),)))
    )
    assert uploaded["file_count"] == 1
    assert evaluate(sess, "document.title") == "picked:resume.txt"

    expect_ok(sess.page_click(ClickOptions(target=sel("#submit"))))
    expect_ok(sess.page_wait(WaitOptions(selector="#result", timeout_ms=5_000)))
    posted = json.loads(str(element_text(sess, "#result")))
    assert posted["name"] == "Alan"
    assert posted["bio"].replace("\r\n", "\n") == "line1\nline2"
    assert posted["country"] == "cn"
    assert posted["tags"] == ["b", "c"]
    assert posted["agree"] == "yes"
    assert posted["plan"] == "pro"
    assert posted["resume"] == {"filename": "resume.txt", "size": len("hello resume")}


def test_missing_element_reports_error(sess: SessionProxy, site: FixtureServer) -> None:
    """Targeting a selector that never appears yields a structured failure."""
    _open_forms(sess, site)
    resp = sess.page_fill(
        FillOptions(target=sel("#does-not-exist"), text="x", timeout_ms=SHORT_TIMEOUT_MS)
    )
    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code in {ErrorCode.TIMEOUT, ErrorCode.ELEMENT_NOT_FOUND}
