"""Sentry SDK 3.x span helpers.

sentry-sdk 3 removed `start_transaction`, changed `start_span` kwargs, and replaced
`set_data` / `set_status` with attribute/status APIs. These helpers keep call sites
readable while matching the new tracing model.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from .config import send_pii_enabled


def _attr_value(value: Any) -> Any:
    """Coerce values to attribute-safe primitives for sentry-sdk 3."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_attr_value(v) for v in value]
    try:
        return json.dumps(value, default=str)[:2000]
    except Exception:
        return repr(value)[:2000]


def set_span_data(span: Any, key: str, value: Any) -> None:
    """Set a span attribute, coercing complex values to JSON/text."""
    if span is None:
        return
    try:
        span.set_attribute(key, _attr_value(value))
    except Exception:
        return


def set_span_payload(span: Any, key: str, value: Any) -> None:
    """Set a span attribute that may hold user data (tool arguments, SPL, request/response bodies).

    `data_collection` only filters what Sentry's integrations collect, not attributes set
    by hand, so these are dropped unless SENTRY_SEND_PII=true. Sizes, counts and statuses
    still go through `set_span_data`.
    """
    if send_pii_enabled():
        set_span_data(span, key, value)


def set_span_status(span: Any, status: str) -> None:
    """Map legacy span statuses onto sentry-sdk 3's ok/error model."""
    if span is None:
        return
    try:
        span.status = "ok" if status == "ok" else "error"
    except Exception:
        return


@contextmanager
def start_span(
    name: str,
    *,
    op: str | None = None,
    description: str | None = None,
    attributes: Mapping[str, Any] | None = None,
) -> Iterator[Any]:
    """Start a span using the sentry-sdk 3 `name`/`attributes` API."""
    import sentry_sdk

    attrs: dict[str, Any] = {}
    if op:
        attrs["sentry.op"] = op
    if description:
        attrs["description"] = description
    if attributes:
        for key, value in attributes.items():
            attrs[key] = _attr_value(value)

    with sentry_sdk.start_span(name=name, attributes=attrs or None) as span:
        yield span
