# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared field validation helpers for interaction contracts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from enum import Enum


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


def _opt_int(raw: Mapping[str, object], key: str, *, default: int | None) -> int | None:
    value = raw.get(key, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"Field '{key}' must be an integer or null."
        raise InvalidRequestError(msg, details={"field": key})
    return value


def _opt_float(raw: Mapping[str, object], key: str) -> float | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"Field '{key}' must be a number or null."
        raise InvalidRequestError(msg, details={"field": key})
    return float(value)


def _validate_positive_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or value < 1:
        msg = f"Field '{field_name}' must be a positive integer."
        raise InvalidRequestError(msg, details={"field": field_name})


def _validate_nonnegative_int(value: int, field_name: str) -> None:
    if isinstance(value, bool) or value < 0:
        msg = f"Field '{field_name}' must be a non-negative integer."
        raise InvalidRequestError(msg, details={"field": field_name})


def _validate_optional_nonempty(value: str | None, field_name: str) -> None:
    if value is not None and (not isinstance(value, str) or not value):
        msg = f"Field '{field_name}' must be a non-empty string or null."
        raise InvalidRequestError(msg, details={"field": field_name})


def _coerce_enum(value: object, enum_cls: type[Enum], field_name: str) -> Enum:
    if isinstance(value, enum_cls):
        return value
    if isinstance(value, str):
        try:
            return enum_cls(value)
        except ValueError as exc:
            msg = f"Unsupported {field_name}: {value}"
            raise InvalidRequestError(msg, details={"field": field_name}) from exc
    msg = f"Field '{field_name}' must be a valid string."
    raise InvalidRequestError(msg, details={"field": field_name})


def _extract_str_items(
    raw: Mapping[str, object],
    plural_key: str,
    singular_key: str,
) -> tuple[str, ...]:
    items: list[str] = []
    plural = raw.get(plural_key)
    if plural is not None:
        if isinstance(plural, str):
            items.append(plural)
        elif isinstance(plural, (list, tuple)) and all(isinstance(v, str) for v in plural):
            items.extend(plural)
        else:
            msg = f"Field '{plural_key}' must be a string or list of strings."
            raise InvalidRequestError(msg, details={"field": plural_key})

    singular = raw.get(singular_key)
    if singular is not None:
        if not isinstance(singular, str):
            msg = f"Field '{singular_key}' must be a string."
            raise InvalidRequestError(msg, details={"field": singular_key})
        items.append(singular)
    return tuple(items)


def _extract_int_items(
    raw: Mapping[str, object],
    plural_key: str,
    singular_key: str,
) -> tuple[int, ...]:
    items: list[int] = []
    plural = raw.get(plural_key)
    if plural is not None:
        if isinstance(plural, (list, tuple)) and all(
            isinstance(v, int) and not isinstance(v, bool) for v in plural
        ):
            items.extend(plural)
        elif isinstance(plural, int) and not isinstance(plural, bool):
            items.append(plural)
        else:
            msg = f"Field '{plural_key}' must be an integer or list of integers."
            raise InvalidRequestError(msg, details={"field": plural_key})

    singular = raw.get(singular_key)
    if singular is not None:
        if isinstance(singular, bool) or not isinstance(singular, int):
            msg = f"Field '{singular_key}' must be an integer."
            raise InvalidRequestError(msg, details={"field": singular_key})
        items.append(singular)
    return tuple(items)


def _opt_nullable_bool(raw: Mapping[str, object], key: str) -> bool | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    msg = f"Field '{key}' must be a boolean or null."
    raise InvalidRequestError(msg, details={"field": key})
