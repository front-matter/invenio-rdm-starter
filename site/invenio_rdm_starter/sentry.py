"""Sentry (GlitchTip) reporting beyond errors.

Sentry receives log events at ERROR and above (structlog's SentryProcessor in
gunicorn.conf.py and celery_logging.py). Some warnings deserve an issue too:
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

# Fields of the event added as Sentry context (no request data).
CONTEXT_KEYS = ("index", "aggregations", "cause", "causes")


def report_service_warnings(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """structlog processor: send warnings of WARNING_SERVICES to Sentry.

    Place it after ``add_log_level``. One issue per service, event and
    cause (the fingerprint), with the event's fields as context.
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
            "event", {k: event_dict[k] for k in CONTEXT_KEYS if k in event_dict}
        )
        sentry_sdk.capture_message(
            f"{event}: {cause}" if cause else event, level="warning"
        )
    return event_dict
