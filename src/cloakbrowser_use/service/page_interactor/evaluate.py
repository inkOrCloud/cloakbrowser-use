# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""JavaScript evaluation executor."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ActionTimeoutError,
    ElementNotFoundError,
    EvalError,
)
from cloakbrowser_use.service.page_interactor.cdp import _cdp_query_node_id
from cloakbrowser_use.service.page_interactor.constants import (
    _CDP_ERRORS,
    _EVAL_ACTION_NAME,
    _MS_PER_SECOND,
    _page_action_error_types,
)
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        EvalOptions,
    )
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


def _clean_js_expression(expression: str) -> str:
    return expression.strip().removesuffix(";").strip()


def _build_page_cdp_expression(options: EvalOptions) -> str:
    cleaned = _clean_js_expression(options.expression)
    if options.has_arg:
        encoded_arg = json.dumps(options.arg, allow_nan=False)
        return (
            f"((__fn, __arg) => typeof __fn === 'function' ? __fn(__arg) : __fn)"
            f"(({cleaned}), {encoded_arg})"
        )
    return f"((__fn) => typeof __fn === 'function' ? __fn() : __fn)(({cleaned}))"


def _build_element_cdp_function(expression: str) -> str:
    cleaned = _clean_js_expression(expression)
    return (
        "function(arg) {\n"
        "  const __target = this;\n"
        f"  const __fn = ({cleaned});\n"
        '  return typeof __fn === "function"\n'
        "    ? (arguments.length > 0 ? __fn.call(__target, __target, arg) "
        ": __fn.call(__target, __target))\n"
        "    : __fn;\n"
        "}"
    )


def _extract_cdp_eval_value(resp: dict[str, object]) -> tuple[object, bool]:
    exc_details = resp.get("exceptionDetails")
    if isinstance(exc_details, dict):
        exc_obj = exc_details.get("exception")
        description = exc_obj.get("description") if isinstance(exc_obj, dict) else None
        text = exc_details.get("text")
        msg = str(description or text or "JavaScript evaluation failed.")
        raise EvalError(msg, details={"exception": exc_details})

    result = resp.get("result")
    if not isinstance(result, dict):
        return (None, True)
    remote_type = result.get("type")
    if remote_type == "undefined":
        return (None, True)
    if "value" not in result:
        msg = (
            "Evaluation result is not JSON-serializable; "
            "return a primitive, array, or plain object."
        )
        raise EvalError(msg, details={"remote_type": remote_type})
    return (result["value"], False)


def _classify_eval_result(value: object, *, is_undefined: bool) -> str:
    if is_undefined:
        return "undefined"
    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError) as exc:
        msg = f"Evaluation result is not JSON-serializable: {exc}"
        raise EvalError(msg) from exc

    type_map: dict[type[object], str] = {
        bool: "boolean",
        int: "number",
        float: "number",
        str: "string",
        list: "array",
        dict: "object",
    }
    if value is None:
        return "null"
    return type_map.get(type(value), "object")


async def _eval_on_cdp_node(
    ctx: PageInteractContext,
    target_label: str,
    resolve_params: dict[str, object],
    options: EvalOptions,
) -> tuple[object, bool]:
    try:
        resolved = await ctx.send_cdp("DOM.resolveNode", resolve_params)
    except _CDP_ERRORS as exc:
        raise ElementNotFoundError(
            target_label,
            reason=f"Target '{target_label}' is stale or detached.",
            details={**resolve_params, "stale": True},
        ) from exc

    obj = resolved.get("object")
    object_id = obj.get("objectId") if isinstance(obj, dict) else None
    if not isinstance(object_id, str) or not object_id:
        raise ElementNotFoundError(
            target_label,
            reason=f"Target '{target_label}' could not be resolved to a DOM object.",
            details={**resolve_params, "stale": True},
        )

    cdp_args = [{"value": options.arg}] if options.has_arg else []
    try:
        resp = await asyncio.wait_for(
            ctx.send_cdp(
                "Runtime.callFunctionOn",
                {
                    "objectId": object_id,
                    "functionDeclaration": _build_element_cdp_function(options.expression),
                    "arguments": cdp_args,
                    "returnByValue": True,
                    "awaitPromise": options.await_promise,
                },
            ),
            timeout=options.timeout_ms / _MS_PER_SECOND,
        )
    except TimeoutError as exc:
        raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
    return _extract_cdp_eval_value(resp)


async def _eval_on_selector(
    ctx: PageInteractContext,
    selector: str,
    options: EvalOptions,
) -> tuple[object, bool]:
    locator_fn = getattr(ctx.page, "locator", None)
    if options.await_promise and callable(locator_fn):
        loc = locator_fn(selector)
        loc_eval = getattr(loc, "evaluate", None)
        if callable(loc_eval):
            coro = (
                loc_eval(options.expression, options.arg, timeout=options.timeout_ms)
                if options.has_arg
                else loc_eval(options.expression, timeout=options.timeout_ms)
            )
            try:
                value = await asyncio.wait_for(
                    coro,
                    timeout=options.timeout_ms / _MS_PER_SECOND,
                )
            except TimeoutError as exc:
                raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
            except _page_action_error_types() as exc:
                if "Selector not found" in str(exc):
                    raise ElementNotFoundError(selector, reason=str(exc)) from exc
                msg = str(exc)
                raise EvalError(msg, details={"target": selector}) from exc
            return (value, False)

    node_id = await _cdp_query_node_id(ctx, selector)
    return await _eval_on_cdp_node(ctx, selector, {"nodeId": node_id}, options)


async def _eval_on_page(ctx: PageInteractContext, options: EvalOptions) -> tuple[object, bool]:
    eval_fn = getattr(ctx.page, "evaluate", None)
    if options.await_promise and callable(eval_fn):
        coro = (
            eval_fn(options.expression, options.arg)
            if options.has_arg
            else eval_fn(options.expression)
        )
        try:
            value = await asyncio.wait_for(coro, timeout=options.timeout_ms / _MS_PER_SECOND)
        except TimeoutError as exc:
            raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
        except _page_action_error_types() as exc:
            msg = str(exc)
            raise EvalError(msg) from exc
        return (value, False)

    try:
        resp = await asyncio.wait_for(
            ctx.send_cdp(
                "Runtime.evaluate",
                {
                    "expression": _build_page_cdp_expression(options),
                    "returnByValue": True,
                    "awaitPromise": options.await_promise,
                },
            ),
            timeout=options.timeout_ms / _MS_PER_SECOND,
        )
    except TimeoutError as exc:
        raise ActionTimeoutError(_EVAL_ACTION_NAME, options.timeout_ms) from exc
    return _extract_cdp_eval_value(resp)


async def interact_page_eval(
    ctx: PageInteractContext,
    options: EvalOptions,
) -> dict[str, object]:
    """Evaluate a JavaScript expression or function on the active page or element."""
    baseline = _capture_baseline(ctx)
    target = options.target
    target_meta: dict[str, object] | None = None

    if target is not None and target.ref is not None:
        entry = ctx.ref_registry.resolve(ctx.tab_id, target.ref)
        value, is_undefined = await _eval_on_cdp_node(
            ctx,
            target.ref,
            {"backendNodeId": entry.backend_node_id},
            options,
        )
        target_meta = {"ref": entry.ref, "backend_node_id": entry.backend_node_id}
    elif target is not None and target.selector is not None:
        value, is_undefined = await _eval_on_selector(ctx, target.selector, options)
        target_meta = {"selector": target.selector}
    else:
        value, is_undefined = await _eval_on_page(ctx, options)

    result_type = _classify_eval_result(value, is_undefined=is_undefined)
    extra: dict[str, object] = {"result": value, "result_type": result_type}
    if target_meta is not None:
        extra["target"] = target_meta
    return await _finalize_action(ctx, _EVAL_ACTION_NAME, baseline, extra=extra)
