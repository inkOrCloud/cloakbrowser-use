# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fake page CDP command handling."""

from __future__ import annotations

import base64

from tests.fakes.constants import (
    _FAKE_JPEG_BYTES,
    _FAKE_PNG_BYTES,
    _SCROLL_HEIGHT,
    _SCROLL_WIDTH,
    _SUBMIT_BTN_NODE_ID,
    _UNSET,
    _VIEWPORT_HEIGHT,
    _VIEWPORT_WIDTH,
)
from tests.fakes.dom_data import _default_ax_nodes, _default_dom_document, _extra_form_ax_nodes
from tests.fakes.page_eval import FakePageEvalMixin


class FakePageCdpMixin(FakePageEvalMixin):
    """Fake CDP command dispatch for DOM, AXTree, and page-level actions."""

    def _inspect_outer_html(self, params: dict[str, object] | None) -> dict[str, object]:
        node_id = (params or {}).get("nodeId")
        if node_id == _SUBMIT_BTN_NODE_ID:
            return {"outerHTML": '<button id="submit-btn" type="button">Submit</button>'}
        return {
            "outerHTML": (
                f'<html><body><main id="app"><h1>{self._title or self._url}</h1>'
                '<button id="submit-btn" type="button">Submit</button></main></body></html>'
            )
        }

    def _resolve_cdp_node_box(self, method: str, node_id: int) -> dict[str, object]:
        quad = self.node_quads.get(node_id)
        if method == "DOM.getContentQuads":
            return {"quads": [quad]} if quad is not None else {"quads": []}
        return {"model": {"content": quad}} if quad is not None else {}

    def _inspect_dom_interaction_cdp(
        self,
        method: str,
        params: dict[str, object] | None,
    ) -> dict[str, object] | None:
        raw_params = params or {}
        node_id = raw_params.get("backendNodeId") or raw_params.get("nodeId")
        if isinstance(node_id, int) and node_id in self.detached_nodes:
            msg = f"Could not find node {node_id}"
            raise RuntimeError(msg)

        response: dict[str, object] | None = None
        if method == "DOM.scrollIntoViewIfNeeded":
            if isinstance(node_id, int) and node_id not in self.node_quads:
                msg = f"Could not find node {node_id}"
                raise RuntimeError(msg)
            response = {}
        elif method in {"DOM.getContentQuads", "DOM.getBoxModel"} and isinstance(node_id, int):
            response = self._resolve_cdp_node_box(method, node_id)
        elif method == "DOM.focus" and isinstance(node_id, int):
            self.focused_backend_node_id = node_id
            response = {}
        elif method == "DOM.resolveNode" and isinstance(node_id, int):
            response = {"object": {"objectId": f"obj_{node_id}"}}
        elif method == "DOM.setFileInputFiles":
            response = self._handle_fake_set_file_input_files(raw_params)
        elif method == "Runtime.callFunctionOn":
            response = self._handle_fake_call_function_on(raw_params)
        return response

    def _handle_fake_set_file_input_files(self, params: dict[str, object]) -> dict[str, object]:
        target_id = params.get("backendNodeId") or params.get("nodeId")
        if not isinstance(target_id, int) or target_id not in self.node_quads:
            msg = f"Could not find node {target_id}"
            raise RuntimeError(msg)
        if target_id not in self.file_input_nodes:
            msg = f"Node {target_id} is not a file input element."
            raise RuntimeError(msg)
        raw_files = params.get("files")
        files = [str(f) for f in raw_files] if isinstance(raw_files, list) else []
        self.uploaded_files[target_id] = files
        return {}

    def _fake_hit_test(self, node_id: int) -> dict[str, object]:
        self.hit_test_calls.append(node_id)
        by = self.covered_nodes.get(node_id)
        if by is None:
            return {"status": "ok"}
        left = self.cover_checks_left.get(node_id)
        if left is not None:
            if left <= 1:
                self.covered_nodes.pop(node_id)
                self.cover_checks_left.pop(node_id)
            else:
                self.cover_checks_left[node_id] = left - 1
        return {"status": "covered", "by": by}

    def _handle_fake_call_function_on(self, params: dict[str, object]) -> dict[str, object]:
        object_id = str(params.get("objectId", ""))
        node_id = int(object_id.removeprefix("obj_")) if object_id.startswith("obj_") else 0
        fn_decl = str(params.get("functionDeclaration", ""))
        if "__hit_test" in fn_decl:
            return {"result": {"value": self._fake_hit_test(node_id)}}
        if "aria-checked" in fn_decl:
            if node_id not in self.checkbox_states:
                return {"result": {"value": {"actionable": False, "checked": None}}}
            return {
                "result": {
                    "value": {
                        "actionable": node_id not in self.disabled_nodes,
                        "checked": self.checkbox_states[node_id],
                    }
                }
            }
        if "__target = this" in fn_decl:
            return self._eval_cdp_expression(fn_decl, params.get("arguments"), node_id=node_id)
        raw_args = params.get("arguments")
        criteria = (
            raw_args[0].get("value")
            if isinstance(raw_args, list) and raw_args and isinstance(raw_args[0], dict)
            else {}
        )
        crit_map = criteria if isinstance(criteria, dict) else {}
        outcome = self._apply_select(
            node_id,
            values=[str(v) for v in crit_map.get("values", [])],
            labels=[str(lb) for lb in crit_map.get("labels", [])],
            indexes=[int(ix) for ix in crit_map.get("indexes", [])],
        )
        return {
            "result": {
                "value": {
                    "ok": outcome["ok"],
                    "selected": outcome.get("selected"),
                    "reason": outcome.get("reason"),
                }
            }
        }

    def _eval_cdp_expression(
        self,
        expression: str,
        raw_args: object = None,
        *,
        node_id: int | None = None,
    ) -> dict[str, object]:
        if "throw:" in expression:
            return {
                "exceptionDetails": {
                    "text": "Uncaught",
                    "exception": {"description": "ReferenceError: boom"},
                }
            }
        if "undefined_result" in expression:
            return {"result": {"type": "undefined"}}
        if "non_serializable" in expression:
            return {"result": {"type": "object", "description": "Window"}}
        arg: object = _UNSET
        if isinstance(raw_args, list) and raw_args and isinstance(raw_args[0], dict):
            arg = raw_args[0].get("value")
        val = self._eval_sync_js(expression, arg, node_id=node_id)
        return {"result": {"type": type(val).__name__, "value": val}}

    def _inspect_page_action_cdp(
        self,
        method: str,
        params: dict[str, object] | None,
    ) -> dict[str, object] | None:
        raw_params = params or {}
        if method == "Page.captureScreenshot":
            fmt = str(raw_params.get("format", "png"))
            raw_bytes = _FAKE_JPEG_BYTES if fmt == "jpeg" else _FAKE_PNG_BYTES
            self.screenshot_calls.append(dict(raw_params))
            return {"data": base64.b64encode(raw_bytes).decode("ascii")}
        if method == "Page.handleJavaScriptDialog":
            self.cdp_dialog_calls.append(dict(raw_params))
            return {}
        if method == "Runtime.evaluate":
            return self._eval_cdp_expression(str(raw_params.get("expression", "")))
        return None

    def inspect_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Serve synthetic CDP responses for page inspection and interaction actions."""
        interaction_result = self._inspect_dom_interaction_cdp(method, params)
        if interaction_result is not None:
            return interaction_result
        page_action_result = self._inspect_page_action_cdp(method, params)
        if page_action_result is not None:
            return page_action_result

        result: dict[str, object] = {}
        if method == "Page.getLayoutMetrics":
            result = {
                "cssVisualViewport": {
                    "clientWidth": _VIEWPORT_WIDTH,
                    "clientHeight": _VIEWPORT_HEIGHT,
                    "pageX": self.scroll_x,
                    "pageY": self.scroll_y,
                    "scale": 1,
                },
                "cssContentSize": {"width": _SCROLL_WIDTH, "height": _SCROLL_HEIGHT},
            }
        elif method == "Page.getFrameTree":
            result = {
                "frameTree": {
                    "frame": {"id": "F1", "url": self._url, "name": ""},
                    "childFrames": [
                        {
                            "frame": {
                                "id": "F2",
                                "url": "https://frame.test/embed",
                                "name": "embed",
                            },
                            "childFrames": [],
                        }
                    ],
                }
            }
        elif method == "DOM.getDocument":
            result = {"root": _default_dom_document(self._url, self._title)}
        elif method == "DOM.querySelector":
            selector = (params or {}).get("selector")
            result = {"nodeId": self.selector_to_node.get(str(selector), 0)}
        elif method == "DOM.getOuterHTML":
            result = self._inspect_outer_html(params)
        elif method == "Accessibility.getFullAXTree":
            frame_id = (params or {}).get("frameId")
            self.last_ax_frame_id = str(frame_id) if frame_id is not None else None
            nodes = _default_ax_nodes(self._title or self._url)
            if self.include_form_ax_nodes:
                nodes = [*nodes, *_extra_form_ax_nodes()]
                nodes[0]["childIds"] = [*list(nodes[0]["childIds"]), "ax8", "ax9", "ax10", "ax11"]
            result = {"nodes": nodes}
        return result
