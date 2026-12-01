# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Output formatters producing structured JSON or concise agent-readable text."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.messages import ActionResponse, DaemonStatus

_BOOL_TRUE_FLAGS = ("focusable", "focused", "disabled", "editable", "checked", "selected")
_PAGE_INTERACTION_ACTIONS = frozenset(
    {
        "page.click",
        "page.hover",
        "page.scroll",
        "page.fill",
        "page.type",
        "page.press",
        "page.select",
        "page.check",
        "page.uncheck",
        "page.back",
        "page.forward",
        "page.reload",
        "page.wait",
        "page.screenshot",
        "page.upload",
        "page.drag",
        "page.dialog",
        "page.eval",
    }
)


def _format_header(response: ActionResponse) -> str:
    header = f"OK {response.action}"
    header_parts: list[str] = []
    if response.session_id is not None:
        header_parts.append(f"session={response.session_id}")
    for meta_key, label in (
        ("browser_id", "browser"),
        ("connection_id", "connection"),
        ("tab_id", "tab"),
    ):
        val = response.meta.get(meta_key)
        if isinstance(val, str):
            header_parts.append(f"{label}={val}")
    if header_parts:
        return f"{header} ({', '.join(header_parts)})"
    return header


def _format_active_element(active: object) -> str | None:
    if not isinstance(active, dict):
        return None
    parts = [str(active.get("tag", ""))]
    if active.get("id"):
        parts.append(f"#{active['id']}")
    if active.get("name"):
        parts.append(f"name={active['name']}")
    if active.get("role"):
        parts.append(f"role={active['role']}")
    if active.get("is_editable"):
        parts.append("editable")
    return " ".join(part for part in parts if part)


def _format_page_state(data: dict[str, object]) -> list[str]:
    lines = [
        f"url: {data.get('url', '')}",
        f"title: {data.get('title', '')}",
        (
            f"status: ready={data.get('ready_state', 'unknown')} "
            f"visibility={data.get('visibility_state', 'unknown')} "
            f"focus={str(bool(data.get('has_focus', False))).lower()}"
        ),
    ]
    vp = data.get("viewport")
    if isinstance(vp, dict):
        lines.append(
            f"viewport: {vp.get('width', 0)}x{vp.get('height', 0)} "
            f"dpr={vp.get('device_pixel_ratio', 1.0)} scale={vp.get('scale', 1.0)}"
        )
    sc = data.get("scroll")
    if isinstance(sc, dict):
        lines.append(
            f"scroll: x={sc.get('x', 0)} y={sc.get('y', 0)} "
            f"size={sc.get('scroll_width', 0)}x{sc.get('scroll_height', 0)} "
            f"at_top={str(bool(sc.get('at_top', False))).lower()} "
            f"at_bottom={str(bool(sc.get('at_bottom', False))).lower()}"
        )
    frames = data.get("frames")
    if isinstance(frames, list):
        lines.append(f"frames: {len(frames)}")
    active_line = _format_active_element(data.get("active_element"))
    if active_line:
        lines.append(f"active_element: {active_line}")
    return lines


def _format_dom_attrs(attrs: object) -> str:
    if not isinstance(attrs, dict) or not attrs:
        return ""
    pairs = [f'{k}="{v}"' for k, v in attrs.items()]
    return " " + " ".join(pairs)


def _render_dom_tree(node: dict[str, object], indent: int, lines: list[str]) -> None:
    prefix = "  " * indent
    ref = f"[{node['ref']}] " if isinstance(node.get("ref"), str) else ""
    shadow = f" (shadow:{node['shadow_root']})" if isinstance(node.get("shadow_root"), str) else ""
    tag = str(node.get("tag", "node"))
    attr_str = _format_dom_attrs(node.get("attributes"))
    text = f' "{node["text"]}"' if isinstance(node.get("text"), str) else ""
    lines.append(f"{prefix}{ref}<{tag}{attr_str}>{shadow}{text}")
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                _render_dom_tree(child, indent + 1, lines)


def _format_page_dom(data: dict[str, object]) -> list[str]:
    fmt = str(data.get("format", "tree"))
    truncated = str(bool(data.get("truncated", False))).lower()
    if fmt in ("html", "text"):
        total_chars = data.get("total_chars", 0)
        lines = [f"format={fmt} chars={total_chars} truncated={truncated}"]
        content = data.get(fmt)
        if isinstance(content, str) and content:
            lines.append(content)
        return lines

    summary = (
        f"format=tree snapshot={data.get('snapshot_id')} "
        f"refs={data.get('ref_count', 0)} nodes={data.get('node_count', 0)} "
        f"truncated={truncated}"
    )
    lines = [summary]
    root = data.get("root")
    if isinstance(root, dict):
        _render_dom_tree(root, 0, lines)
    return lines


def _format_ax_props(props: object) -> str:
    if not isinstance(props, dict) or not props:
        return ""
    parts: list[str] = []
    for key, val in props.items():
        if key in _BOOL_TRUE_FLAGS and val is True:
            parts.append(key)
        else:
            parts.append(f"{key}={val}")
    return f" ({', '.join(parts)})" if parts else ""


def _render_ax_tree(node: dict[str, object], indent: int, lines: list[str]) -> None:
    prefix = "  " * indent
    ref = f"[{node['ref']}] " if isinstance(node.get("ref"), str) else ""
    role = str(node.get("role", "unknown"))
    name = f' "{node["name"]}"' if isinstance(node.get("name"), str) else ""
    val = f" value={node['value']!r}" if node.get("value") is not None else ""
    props = _format_ax_props(node.get("properties"))
    lines.append(f"{prefix}{ref}{role}{name}{val}{props}")
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                _render_ax_tree(child, indent + 1, lines)


def _format_page_axtree(data: dict[str, object]) -> list[str]:
    truncated = str(bool(data.get("truncated", False))).lower()
    if data.get("raw") is True:
        summary = (
            f"raw=true nodes={data.get('node_count', 0)} "
            f"raw_nodes={data.get('total_raw_nodes', 0)} truncated={truncated}"
        )
        lines = [summary]
        nodes = data.get("nodes")
        if isinstance(nodes, list):
            lines.append(json.dumps(nodes, ensure_ascii=False, indent=2))
        return lines

    compact = str(bool(data.get("compact", True))).lower()
    summary = (
        f"snapshot={data.get('snapshot_id')} refs={data.get('ref_count', 0)} "
        f"nodes={data.get('node_count', 0)} raw_nodes={data.get('total_raw_nodes', 0)} "
        f"compact={compact} truncated={truncated}"
    )
    lines = [summary]
    root = data.get("root")
    if isinstance(root, dict):
        _render_ax_tree(root, 0, lines)
    return lines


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


def format_response(response: ActionResponse, *, as_json: bool = False) -> str:
    """Format an ActionResponse for CLI stdout."""
    if as_json:
        return json.dumps(response.to_dict(), ensure_ascii=False)

    if not response.ok:
        code = response.error.code.value if response.error is not None else "UNKNOWN"
        message = response.error.message if response.error is not None else "Action failed."
        return f"ERROR [{code}]: {message}"

    lines = [_format_header(response)]
    if response.data:
        if response.action == "page.state":
            lines.extend(_format_page_state(response.data))
        elif response.action == "page.dom":
            lines.extend(_format_page_dom(response.data))
        elif response.action == "page.axtree":
            lines.extend(_format_page_axtree(response.data))
        elif response.action in _PAGE_INTERACTION_ACTIONS:
            lines.extend(_format_page_interaction(response.data))
        else:
            lines.append(json.dumps(response.data, ensure_ascii=False, indent=2))
    return "\n".join(lines)


def format_daemon_status(status: DaemonStatus, *, as_json: bool = False) -> str:
    """Format a DaemonStatus snapshot for CLI stdout."""
    if as_json:
        return json.dumps(status.to_dict(), ensure_ascii=False)

    state = "running" if status.running else "stopped"
    lines = [
        f"daemon: {state}",
        f"socket: {status.socket_path}",
    ]
    if status.pid is not None:
        lines.append(f"pid: {status.pid}")
    if status.version is not None:
        lines.append(f"version: {status.version}")
    if status.running:
        lines.append(f"sessions: {status.session_count}")
    return "\n".join(lines)
