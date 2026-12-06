"""Tests for sending invenio-search-paradedb warnings to Sentry."""

import logging
from collections.abc import Iterator
from typing import Any

import pytest
import sentry_sdk
import structlog
from invenio_rdm_starter import celery_logging
from invenio_rdm_starter.config import LOGGING_SENTRY_INIT_KWARGS
from sentry_sdk.integrations.flask import FlaskIntegration

LOGGERS = ("", "invenio", "flask", "flask.app", "celery", "celery.task")


@pytest.fixture()
def events(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict[str, Any]]]:
    """Sentry events captured by a transport, with the app's logging setup.

    Sentry is initialised like invenio-logging does (FlaskIntegration plus
    LOGGING_SENTRY_INIT_KWARGS); logging like in a Celery worker.
    """
    captured: list[dict[str, Any]] = []

    class Transport(sentry_sdk.transport.Transport):
        def capture_envelope(self, envelope: Any) -> None:
            for item in envelope.items:
                if item.type == "event":
                    captured.append(item.payload.json)

    state = {
        name: (list(logging.getLogger(name).handlers), logging.getLogger(name).level)
        for name in LOGGERS
    }
    monkeypatch.delenv("INVENIO_DEBUG", raising=False)
    sentry_sdk.init(
        dsn="https://key@glitchtip.example.org/1",
        transport=Transport,
        integrations=[FlaskIntegration()],
        **LOGGING_SENTRY_INIT_KWARGS,
    )
    celery_logging.configure_celery_logging()
    yield captured
    sentry_sdk.init()  # no DSN: disabled
    structlog.reset_defaults()
    for name, (handlers, level) in state.items():
        logging.getLogger(name).handlers = handlers
        logging.getLogger(name).setLevel(level)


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


def test_warning_fields_are_the_issue_context(events: list[dict[str, Any]]) -> None:
    """All fields of the warning, here the error, reach the issue."""
    error = "(psycopg2.errors.InsufficientPrivilege) must be owner of extension"
    log = structlog.get_logger().bind(service="invenio-search-paradedb")
    log.warning("pg_search extension not updated", error=error, worker_pid=7)
    log.warning("long", error="x" * 5000, versions=("0.26.6", object()))
    sentry_sdk.flush()
    assert events[0]["contexts"]["event"] == {"error": error, "worker_pid": 7}
    long = events[1]["contexts"]["event"]
    assert len(long["error"]) == 2001
    assert long["versions"][0] == "0.26.6"
    assert long["versions"][1].startswith("<object object")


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
    logging.getLogger("invenio").error("stdlib error")
    sentry_sdk.flush()
    assert [e.get("message") or e["logentry"]["message"] for e in events] == [
        "database unreachable",
        "stdlib error",
    ]


@pytest.mark.parametrize(
    "log",
    [
        lambda: structlog.get_logger().exception("task failed"),
        lambda: logging.getLogger("celery.task").exception("task failed"),
    ],
)
def test_logged_exceptions_have_their_traceback(
    events: list[dict[str, Any]], log: Any
) -> None:
    try:
        1 / 0  # noqa: B018
    except ZeroDivisionError:
        log()
    sentry_sdk.flush()
    assert len(events) == 1
    (value,) = events[0]["exception"]["values"]
    assert value["type"] == "ZeroDivisionError"
    assert value["stacktrace"]["frames"]


def test_unhandled_exceptions_are_reported_once(
    events: list[dict[str, Any]],
) -> None:
    """Flask logs the exception its Sentry integration reports: one event."""
    try:
        1 / 0  # noqa: B018
    except ZeroDivisionError as exc:
        logging.getLogger("flask.app").exception("Exception on /x [GET]")
        sentry_sdk.capture_exception(exc)  # what FlaskIntegration does
    sentry_sdk.flush()
    assert len(events) == 1
    assert events[0]["exception"]["values"][0]["type"] == "ZeroDivisionError"
