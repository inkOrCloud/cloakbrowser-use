# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared field validation helpers for page contracts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError

if TYPE_CHECKING:
    from collections.abc import Mapping


def _req_str(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string."
    raise InvalidRequestError(msg, details={"field": key})


def _req_nonempty_str(raw: Mapping[str, object], key: str) -> str:
    value = raw.get(key)
    if isinstance(value, str) and value:
        return value
    msg = f"Field '{key}' must be a non-empty string."
    raise InvalidRequestError(msg, details={"field": key})


def _opt_str(raw: Mapping[str, object], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    msg = f"Field '{key}' must be a string or null."
    raise InvalidRequestError(msg, details={"field": key})


def _opt_bool(raw: Mapping[str, object], key: str, *, default: bool) -> bool:
    value = raw.get(key, default)
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean."
    raise InvalidRequestError(msg, details={"field": key})


def _req_bool(raw: Mapping[str, object], key: str) -> bool:
    value = raw.get(key)
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean."
    raise InvalidRequestError(msg, details={"field": key})


def _req_int(raw: Mapping[str, object], key: str) -> int:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"Field '{key}' must be an integer."
        raise InvalidRequestError(msg, details={"field": key})
    return value


def _opt_int(raw: Mapping[str, object], key: str, *, default: int | None) -> int | None:
    value = raw.get(key, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"Field '{key}' must be an integer or null."
        raise InvalidRequestError(msg, details={"field": key})
    return value


def _req_float(raw: Mapping[str, object], key: str) -> float:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"Field '{key}' must be a number."
        raise InvalidRequestError(msg, details={"field": key})
    return float(value)


def _opt_float(raw: Mapping[str, object], key: str, *, default: float) -> float:
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"Field '{key}' must be a number."
        raise InvalidRequestError(msg, details={"field": key})
    return float(value)


def _require_mapping(value: object, field_name: str) -> Mapping[str, object]:
    if not isinstance(value, dict):
        msg = f"Field '{field_name}' must be an object."
        raise InvalidRequestError(msg, details={"field": field_name})
    return value


def _validate_positive_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or value < 1:
        msg = f"Field '{field_name}' must be a positive integer."
        raise InvalidRequestError(msg, details={"field": field_name})


def _validate_optional_nonempty(value: str | None, field_name: str) -> None:
    if value is not None and (not isinstance(value, str) or not value):
        msg = f"Field '{field_name}' must be a non-empty string or null."
        raise InvalidRequestError(msg, details={"field": field_name})
