# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Text rendering for page interaction results."""

from __future__ import annotations

import json
from pathlib import Path


def _format_target_summary(target: object) -> str | None:
    if not isinstance(target, dict):
        return None
    parts: list[str] = []
    if isinstance(target.get("ref"), str):
        parts.append(f"ref={target['ref']}")
    elif isinstance(target.get("selector"), str):
        parts.append(f"selector={target['selector']}")
    if isinstance(target.get("x"), (int, float)) and isinstance(target.get("y"), (int, float)):
        parts.append(f"({target['x']}, {target['y']})")
    return " ".join(parts) if parts else None


def _format_interaction_details(data: dict[str, object]) -> list[str]:
    lines: list[str] = []
    if isinstance(data.get("key"), str):
        lines.append(f"key: {data['key']}")
    if isinstance(data.get("text_length"), int):
        cleared = str(bool(data.get("cleared", False))).lower()
        submitted = str(bool(data.get("submitted", False))).lower()
        lines.append(f"input: chars={data['text_length']} cleared={cleared} submitted={submitted}")
    if isinstance(data.get("selected"), list):
        lines.append(f"selected: {', '.join(str(v) for v in data['selected'])}")
    if isinstance(data.get("checked"), bool):
        checked = str(data["checked"]).lower()
        changed = str(bool(data.get("changed", False))).lower()
        lines.append(f"state: checked={checked} changed={changed}")
    if isinstance(data.get("waited_ms"), (int, float)):
        matched = data.get("matched")
        suffix = f" ({', '.join(str(m) for m in matched)})" if isinstance(matched, list) else ""
        lines.append(f"waited: {data['waited_ms']}ms{suffix}")
    if isinstance(data.get("navigated"), bool):
        lines.append(f"navigated: {str(data['navigated']).lower()}")
    lines.extend(_format_advanced_details(data))
    return lines


def _format_advanced_details(data: dict[str, object]) -> list[str]:
    lines: list[str] = []
    if data.get("action") == "screenshot":
        parts = [f"image: {data.get('format', 'png')} ({data.get('bytes', 0)} bytes)"]
        if isinstance(data.get("path"), str):
            parts.append(f"path={data['path']}")
        if isinstance(data.get("base64"), str):
            parts.append(f"base64={len(data['base64'])} chars")
        lines.append(" ".join(parts))

    files = data.get("files")
    if isinstance(files, list):
        names = ", ".join(Path(str(item)).name for item in files)
        lines.append(f"files ({len(files)}): {names}")

    if data.get("action") == "drag":
        src = _format_target_summary(data.get("source")) or "<source>"
        dst = _format_target_summary(data.get("target")) or "<target>"
        lines = [f"drag: {src} -> {dst} (steps={data.get('steps', 1)})"]

    if isinstance(data.get("dialog_action"), str):
        handled = str(bool(data.get("handled", False))).lower()
        armed = str(bool(data.get("armed", False))).lower()
        pending = data.get("pending") is not None
        history = data.get("history")
        history_len = len(history) if isinstance(history, list) else 0
        lines.append(
            f"dialog: action={data['dialog_action']} handled={handled} "
            f"armed={armed} pending={str(pending).lower()} history={history_len}"
        )

    if data.get("action") == "eval":
        res_type = str(data.get("result_type", "unknown"))
        if res_type == "undefined":
            lines.append("result (undefined): undefined")
        else:
            result_val = data.get("result")
            if isinstance(result_val, (dict, list)):
                rendered = json.dumps(result_val, ensure_ascii=False, indent=2)
                lines.append(f"result ({res_type}):\n{rendered}")
            else:
                rendered = json.dumps(result_val, ensure_ascii=False)
                lines.append(f"result ({res_type}): {rendered}")
    return lines


def _format_page_interaction(data: dict[str, object]) -> list[str]:
    lines: list[str] = []
    if data.get("action") != "drag":
        target_line = _format_target_summary(data.get("target"))
        if target_line is not None:
            lines.append(f"target: {target_line}")
    lines.extend(_format_interaction_details(data))

    scroll = data.get("scroll")
    if isinstance(scroll, dict):
        lines.append(
            f"scroll: x={scroll.get('x', 0)} y={scroll.get('y', 0)} "
            f"at_top={str(bool(scroll.get('at_top', False))).lower()} "
            f"at_bottom={str(bool(scroll.get('at_bottom', False))).lower()}"
        )

    url_changed = bool(data.get("url_changed", False))
    url_suffix = " (changed)" if url_changed else ""
    lines.append(f"url: {data.get('url', '')}{url_suffix}")

    new_tabs = data.get("new_tabs")
    if isinstance(new_tabs, list) and new_tabs:
        lines.append(f"new_tabs: {', '.join(str(tid) for tid in new_tabs)}")
    if data.get("refs_invalidated") is True:
        lines.append("refs_invalidated: true")
    return lines
