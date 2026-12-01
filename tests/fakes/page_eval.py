# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake page JavaScript evaluation methods."""

from __future__ import annotations

import asyncio

from tests.fakes.constants import (
    _EVAL_SLEEP_S,
    _LONG_EVAL_LEN,
    _SCROLL_HEIGHT,
    _SCROLL_WIDTH,
    _SUBMIT_BTN_NODE_ID,
    _UNSET,
    _VIEWPORT_HEIGHT,
    _VIEWPORT_WIDTH,
)
from tests.fakes.page_actions import FakePageActionsMixin


class FakePageEvalMixin(FakePageActionsMixin):
    """Synthetic page.evaluate and JS helper fakes."""

    async def evaluate(self, expression: str, arg: object = _UNSET) -> object:
        """Evaluate synthetic scrollTo, readyState, innerText, or test JS expressions."""
        if "window.scrollTo(0, 0)" in expression:
            self.scroll_y = 0.0
            return True
        if "window.scrollTo(" in expression and "scrollHeight" in expression:
            self.scroll_y = _SCROLL_HEIGHT - _VIEWPORT_HEIGHT
            return True
        if expression.strip() == "() => document.readyState":
            return self.ready_state
        if expression.strip() == "() => (document.body && document.body.innerText) || ''":
            return self.body_text
        if "documentElement" in expression and "readyState" in expression:
            return {
                "ready_state": self.ready_state,
                "visibility_state": self.visibility_state,
                "has_focus": self.has_focus,
                "lang": self.lang,
                "charset": self.charset,
                "device_pixel_ratio": 2.0,
                "inner_width": _VIEWPORT_WIDTH,
                "inner_height": _VIEWPORT_HEIGHT,
                "scroll_x": self.scroll_x,
                "scroll_y": self.scroll_y,
                "scroll_width": _SCROLL_WIDTH,
                "scroll_height": _SCROLL_HEIGHT,
                "active_element": {
                    "tag": "input",
                    "id": "search",
                    "name": "q",
                    "role": "searchbox",
                    "type": "text",
                    "is_editable": True,
                    "text": None,
                },
            }
        return await self.run_synthetic_eval(expression, arg)

    async def run_synthetic_eval(
        self,
        expression: str,
        arg: object = _UNSET,
        *,
        node_id: int | None = None,
    ) -> object:
        """Execute synthetic JS evaluation rules for unit/CLI tests."""
        if "sleep:" in expression:
            await asyncio.sleep(_EVAL_SLEEP_S)
            return "slept"
        return self._eval_sync_js(expression, arg, node_id=node_id)

    def _eval_sync_js(
        self,
        expression: str,
        arg: object = _UNSET,
        *,
        node_id: int | None = None,
    ) -> object:
        if "throw:" in expression:
            msg = "ReferenceError: boom"
            raise RuntimeError(msg)
        result: object = {"expression": expression, "node_id": node_id}
        if "non_serializable" in expression:
            result = object()
        elif "nav:" in expression:
            target = expression.split("nav:", 1)[1].strip(" ;'\")")
            self._url = target
            self._title = f"Title for {target}"
            result = target
        elif "long-65k" in expression:
            result = "x" * _LONG_EVAL_LEN
        elif "echo" in expression:
            result = {"echo": None if arg is _UNSET else arg, "has_arg": arg is not _UNSET}
        elif "el.text" in expression or "innerText" in expression:
            result = "Submit" if node_id == _SUBMIT_BTN_NODE_ID else f"node-{node_id}"
        elif "el.tagName" in expression:
            result = "BUTTON" if node_id == _SUBMIT_BTN_NODE_ID else "INPUT"
        elif "document.title" in expression:
            result = self._title
        elif "location.href" in expression:
            result = self._url
        return result

    def _apply_select(
        self,
        node_id: int,
        *,
        values: list[str],
        labels: list[str],
        indexes: list[int],
    ) -> dict[str, object]:
        opts = self.select_options.get(node_id)
        if opts is None:
            return {"ok": False, "reason": "Target element is not a <select> element."}
        chosen: list[str] = []
        for idx, opt in enumerate(opts):
            if opt["value"] in values or opt["label"] in labels or idx in indexes:
                chosen.append(opt["value"])
        if not chosen:
            return {"ok": False, "reason": "No matching <option> found in <select>."}
        self.selected_values[node_id] = [chosen[0]]
        return {"ok": True, "selected": [chosen[0]], "selected_list": [chosen[0]]}
