"""Sentry (GlitchTip) reporting beyond errors.

Sentry receives log events at ERROR and above (structlog's SentryProcessor in
server_logging.py and celery_logging.py). Some warnings deserve an issue too:
invenio-search-paradedb warns when part of a search unexpectedly runs in SQL
instead of inside ParadeDB, or when aggregations are returned empty to protect
the database. The search still works, so it is not an error, but it is slow
or incomplete, and it usually points to a bug. It warns once per process and
cause, so the volume stays small.
"""

from typing import Any

import sentry_sdk

# Services whose WARNING events become Sentry issues.
WARNING_SERVICES = frozenset({"invenio-search-paradedb"})

# Fields of the event that Sentry shows elsewhere (message, level, tags,
# timestamp) or that are structlog internals; the others become its context.
STANDARD_KEYS = frozenset(
    {"event", "level", "logger", "timestamp", "service", "exc_info", "stack_info"}
)

# Longest string value kept in the context.
MAX_VALUE_LENGTH = 2000


def _context_value(value: Any) -> Any:
    """A value Sentry can serialise, with long strings cut."""
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    if isinstance(value, (list, tuple)):
        return [_context_value(v) for v in value]
    text = value if isinstance(value, str) else repr(value)
    return text if len(text) <= MAX_VALUE_LENGTH else text[:MAX_VALUE_LENGTH] + "…"


def report_service_warnings(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """structlog processor: send warnings of WARNING_SERVICES to Sentry.

    Place it after ``add_log_level``. One issue per service, event and
    cause (the fingerprint), with the event's other fields (e.g. ``error``,
    ``index``, ``aggregations``) as the context "event".
    """
    service = event_dict.get("service")
    if event_dict.get("level") != "warning" or service not in WARNING_SERVICES:
        return event_dict
    event = str(event_dict.get("event", ""))
    cause = str(event_dict.get("cause", ""))
    with sentry_sdk.new_scope() as scope:
        scope.fingerprint = [service, event, cause]
        scope.set_tag("service", service)
        scope.set_context(
            "event",
            {
                k: _context_value(v)
                for k, v in event_dict.items()
                if k not in STANDARD_KEYS and not k.startswith("_")
            },
        )
        sentry_sdk.capture_message(
            f"{event}: {cause}" if cause else event, level="warning"
        )
    return event_dict
