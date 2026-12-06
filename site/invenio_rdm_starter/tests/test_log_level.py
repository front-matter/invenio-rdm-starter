"""Tests for the console log level of web and workers."""

import io
import logging
from collections.abc import Iterator

import pytest
import structlog
from invenio_rdm_starter import celery_logging

LOGGERS = ("", "invenio", "flask", "flask.app", "celery", "celery.task")


@pytest.fixture()
def stderr(monkeypatch: pytest.MonkeyPatch) -> Iterator[io.StringIO]:
    """The worker's log output at INVENIO_LOGGING_CONSOLE_LEVEL=WARNING."""
    state = {
        name: (list(logging.getLogger(name).handlers), logging.getLogger(name).level)
        for name in LOGGERS
    }
    output = io.StringIO()
    monkeypatch.setattr("sys.stderr", output)
    monkeypatch.setenv("INVENIO_LOGGING_CONSOLE_LEVEL", "WARNING")
    monkeypatch.delenv("INVENIO_DEBUG", raising=False)
    celery_logging.configure_celery_logging()
    yield output
    structlog.reset_defaults()
    for name, (handlers, level) in state.items():
        logging.getLogger(name).handlers = handlers
        logging.getLogger(name).setLevel(level)


def test_debug_of_invenio_logger_stays_out(stderr: io.StringIO) -> None:
    """invenio-logging sets the "invenio" logger to DEBUG; the handler's
    level keeps its debug messages out of the logs."""
    logging.getLogger("invenio").setLevel(logging.DEBUG)  # as invenio-logging
    logging.getLogger("invenio").debug("A resource error handler caught ...")
    structlog.get_logger("invenio_search_paradedb").debug("aggregations run in SQL")
    logging.getLogger("invenio").warning("shown")
    lines = [line for line in stderr.getvalue().splitlines() if line]
    assert len(lines) == 1
    assert '"shown"' in lines[0]
