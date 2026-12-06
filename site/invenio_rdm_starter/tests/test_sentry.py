"""Tests for sending invenio-search-paradedb warnings to Sentry."""

import logging
from collections.abc import Iterator
from typing import Any

import pytest
import sentry_sdk
import structlog
from invenio_rdm_starter.config import LOGGING_SENTRY_INIT_KWARGS
from invenio_rdm_starter.sentry import report_service_warnings
from structlog_sentry import SentryProcessor


@pytest.fixture()
def events() -> Iterator[list[dict[str, Any]]]:
    """Sentry events, captured by a transport instead of being sent."""
    captured: list[dict[str, Any]] = []

    class Transport(sentry_sdk.transport.Transport):
        def capture_envelope(self, envelope: Any) -> None:
            for item in envelope.items:
                if item.type == "event":
                    captured.append(item.payload.json)

    sentry_sdk.init(
        dsn="https://key@glitchtip.example.org/1",
        transport=Transport,
        **LOGGING_SENTRY_INIT_KWARGS,
    )
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            report_service_warnings,
            SentryProcessor(event_level=logging.ERROR),
            structlog.processors.KeyValueRenderer(),
        ],
        logger_factory=structlog.ReturnLoggerFactory(),
        cache_logger_on_first_use=False,
    )
    yield captured
    structlog.reset_defaults()
    sentry_sdk.init()  # no DSN: disabled


def test_search_fallback_warning_is_an_issue(events: list[dict[str, Any]]) -> None:
    log = structlog.get_logger().bind(service="invenio-search-paradedb")
    log.warning(
        "aggregations run in SQL",
        index="rdmrecords-records",
        aggregations=["subjects"],
        cause="ParadeDB refused them: str_dict_column must exist",
    )
    sentry_sdk.flush()
    assert len(events) == 1
    event = events[0]
    assert event["level"] == "warning"
    assert event["message"] == (
        "aggregations run in SQL: ParadeDB refused them: str_dict_column must exist"
    )
    assert event["fingerprint"] == [
        "invenio-search-paradedb",
        "aggregations run in SQL",
        "ParadeDB refused them: str_dict_column must exist",
    ]
    assert event["tags"]["service"] == "invenio-search-paradedb"
    assert event["contexts"]["event"]["aggregations"] == ["subjects"]


def test_other_warnings_and_debug_stay_in_the_logs(
    events: list[dict[str, Any]],
) -> None:
    structlog.get_logger().bind(service="invenio-rdm-starter").warning("stats")
    paradedb = structlog.get_logger().bind(service="invenio-search-paradedb")
    paradedb.debug("query runs in SQL", causes=["wildcard [title]"])
    paradedb.info("index created")
    sentry_sdk.flush()
    assert events == []


def test_errors_are_reported_once(events: list[dict[str, Any]]) -> None:
    """SentryProcessor sends errors; the SDK's logging integration is off."""
    structlog.get_logger().error("database unreachable")
    logging.getLogger("invenio").error("stdlib error")  # not through structlog
    sentry_sdk.flush()
    assert [e.get("message") or e["logentry"]["message"] for e in events] == [
        "database unreachable"
    ]
