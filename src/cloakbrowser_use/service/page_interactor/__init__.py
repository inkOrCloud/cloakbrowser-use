# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page interaction executors supporting element refs, CSS selectors, and coordinates."""

from __future__ import annotations

from cloakbrowser_use.service.page_interactor.capture import (
    _capture_cdp_screenshot,
    _capture_screenshot_bytes,
    _capture_selector_screenshot,
    _write_screenshot_bytes,
    interact_page_screenshot,
)
from cloakbrowser_use.service.page_interactor.cdp import (
    _box_for_cdp_target,
    _box_from_flat_coords,
    _call_on_backend_node,
    _cdp_query_node_id,
    _require_keyboard,
    _require_mouse,
    _resolve_ref_box,
)
from cloakbrowser_use.service.page_interactor.constants import (
    _CDP_ERRORS,
    _DOUBLE_CLICK_COUNT,
    _DRAG_STEP_DELAY_S,
    _EVAL_ACTION_NAME,
    _MIN_QUAD_COORDS,
    _MS_PER_SECOND,
    _PAGE_ERRORS,
    _PAGE_TARGET_LABEL,
    _POLL_INTERVAL_S,
    _SELECT_ALL_KEY,
    _STABILITY_RETRY_DELAY_S,
    _WAIT_ACTION_NAME,
    _page_action_error_types,
)
from cloakbrowser_use.service.page_interactor.context import (
    PageInteractContext,
    _ActionBaseline,
    _capture_baseline,
    _ElementBox,
    _eval_expression,
    _finalize_action,
    _to_inspect_ctx,
)
from cloakbrowser_use.service.page_interactor.dialog import (
    interact_page_dialog,
)
from cloakbrowser_use.service.page_interactor.drag import (
    _resolve_drag_point,
    interact_page_drag,
)
from cloakbrowser_use.service.page_interactor.errors import (
    _run_selector_with_retry,
    _translate_exception,
)
from cloakbrowser_use.service.page_interactor.evaluate import (
    _build_element_cdp_function,
    _build_page_cdp_expression,
    _classify_eval_result,
    _clean_js_expression,
    _eval_on_cdp_node,
    _eval_on_page,
    _eval_on_selector,
    _extract_cdp_eval_value,
    interact_page_eval,
)
from cloakbrowser_use.service.page_interactor.form import (
    _check_by_ref,
    _check_by_selector,
    interact_page_check,
    interact_page_select,
)
from cloakbrowser_use.service.page_interactor.history import (
    _cdp_history_step,
    interact_page_back,
    interact_page_forward,
    interact_page_reload,
)
from cloakbrowser_use.service.page_interactor.keyboard import (
    _focus_ref_or_selector,
    interact_page_fill,
    interact_page_press,
    interact_page_type,
)
from cloakbrowser_use.service.page_interactor.occlusion import (
    _find_blocker,
    _resolve_actionable_ref_box,
)
from cloakbrowser_use.service.page_interactor.pointer import (
    _mouse_click_at,
    _perform_selector_click,
    interact_page_click,
    interact_page_hover,
)
from cloakbrowser_use.service.page_interactor.scripts import (
    _CHECK_STATE_JS,
    _SELECT_OPTION_JS,
)
from cloakbrowser_use.service.page_interactor.scroll import (
    _compute_scroll_deltas,
    _position_cursor_on_target,
    _scroll_target_into_view,
    interact_page_scroll,
)
from cloakbrowser_use.service.page_interactor.upload import (
    _resolve_upload_files,
    interact_page_upload,
)
from cloakbrowser_use.service.page_interactor.wait import (
    _remaining_ms,
    _wait_for_load_state,
    _wait_for_selector,
    _wait_for_text,
    _wait_for_url,
    interact_page_wait,
)

__all__ = [
    "_CDP_ERRORS",
    "_CHECK_STATE_JS",
    "_DOUBLE_CLICK_COUNT",
    "_DRAG_STEP_DELAY_S",
    "_EVAL_ACTION_NAME",
    "_MIN_QUAD_COORDS",
    "_MS_PER_SECOND",
    "_PAGE_ERRORS",
    "_PAGE_TARGET_LABEL",
    "_POLL_INTERVAL_S",
    "_SELECT_ALL_KEY",
    "_SELECT_OPTION_JS",
    "_STABILITY_RETRY_DELAY_S",
    "_WAIT_ACTION_NAME",
    "PageInteractContext",
    "_ActionBaseline",
    "_ElementBox",
    "_box_for_cdp_target",
    "_box_from_flat_coords",
    "_build_element_cdp_function",
    "_build_page_cdp_expression",
    "_call_on_backend_node",
    "_capture_baseline",
    "_capture_cdp_screenshot",
    "_capture_screenshot_bytes",
    "_capture_selector_screenshot",
    "_cdp_history_step",
    "_cdp_query_node_id",
    "_check_by_ref",
    "_check_by_selector",
    "_classify_eval_result",
    "_clean_js_expression",
    "_compute_scroll_deltas",
    "_eval_expression",
    "_eval_on_cdp_node",
    "_eval_on_page",
    "_eval_on_selector",
    "_extract_cdp_eval_value",
    "_finalize_action",
    "_find_blocker",
    "_focus_ref_or_selector",
    "_mouse_click_at",
    "_page_action_error_types",
    "_perform_selector_click",
    "_position_cursor_on_target",
    "_remaining_ms",
    "_require_keyboard",
    "_require_mouse",
    "_resolve_actionable_ref_box",
    "_resolve_drag_point",
    "_resolve_ref_box",
    "_resolve_upload_files",
    "_run_selector_with_retry",
    "_scroll_target_into_view",
    "_to_inspect_ctx",
    "_translate_exception",
    "_wait_for_load_state",
    "_wait_for_selector",
    "_wait_for_text",
    "_wait_for_url",
    "_write_screenshot_bytes",
    "interact_page_back",
    "interact_page_check",
    "interact_page_click",
    "interact_page_dialog",
    "interact_page_drag",
    "interact_page_eval",
    "interact_page_fill",
    "interact_page_forward",
    "interact_page_hover",
    "interact_page_press",
    "interact_page_reload",
    "interact_page_screenshot",
    "interact_page_scroll",
    "interact_page_select",
    "interact_page_type",
    "interact_page_upload",
    "interact_page_wait",
]
