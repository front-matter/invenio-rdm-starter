"""Tests for the web server's logging: Granian through structlog."""

import json
import logging
import time
from pathlib import Path

import pytest
import structlog
from granian.log import LogLevels, configure_logging, log_request_builder

ROOT = Path(__file__).parents[3]
LOG_CONFIG = ROOT / "granian-logging.json"
DOCKERFILE = ROOT / "Dockerfile"


def _access_log_fmt() -> str:
    """The access log format the image starts Granian with."""
    for line in DOCKERFILE.read_text().splitlines():
        line = line.strip()
        if line.startswith("GRANIAN_LOG_ACCESS_FMT="):
            return line.split("=", 1)[1].strip("'")
    raise AssertionError("GRANIAN_LOG_ACCESS_FMT is not set in the Dockerfile")


@pytest.fixture(autouse=True)
def _restore_logging_state():
    """Put back the loggers Granian's dictConfig replaces."""
    names = ("", "_granian", "granian.access", "invenio", "py.warnings")
    state = {
        name: (
            list(logging.getLogger(name).handlers),
            logging.getLogger(name).level,
            logging.getLogger(name).propagate,
        )
        for name in names
    }
    yield
    for name, (handlers, level, propagate) in state.items():
        logger = logging.getLogger(name)
        logger.handlers = handlers
        logger.setLevel(level)
        logger.propagate = propagate
    structlog.reset_defaults()


def _configure(monkeypatch: pytest.MonkeyPatch, level: str = "INFO") -> None:
    monkeypatch.delenv("INVENIO_DEBUG", raising=False)
    monkeypatch.setenv("GRANIAN_LOG_ACCESS_FMT", _access_log_fmt())
    monkeypatch.setenv("INVENIO_LOGGING_CONSOLE_LEVEL", level)
    configure_logging(LogLevels.info, json.loads(LOG_CONFIG.read_text()))


def _lines(capsys: pytest.CaptureFixture[str]) -> list[dict]:
    return [json.loads(line) for line in capsys.readouterr().err.splitlines()]


def _request(path: str, qs: str, headers: dict[str, str]) -> dict:
    return {
        "addr_remote": "10.0.1.5",
        "path": path,
        "qs": qs,
        "method": "GET",
        "scheme": "http",
        "protocol": "HTTP/1.1",
        "headers": headers.get,
    }


def test_the_access_log_is_a_request_event(monkeypatch, capsys) -> None:
    _configure(monkeypatch)
    headers = {"x-forwarded-for": "203.0.113.7", "user-agent": "StarterBot/1.0"}

    log_request_builder(_access_log_fmt())(
        time.time(),
        time.perf_counter(),
        _request("/api/records", "q=joss", headers),
        200,
    )

    [line] = _lines(capsys)
    assert line["event"] == "request"
    assert line["logger"] == "granian.access"
    assert line["level"] == "info"
    assert line["method"] == "GET"
    assert line["path"] == "/api/records"
    assert line["query"] == "q=joss"
    assert line["status"] == 200
    assert isinstance(line["duration_ms"], float)
    # The client, not the proxy in front.
    assert line["remote_addr"] == "203.0.113.7"
    assert line["user_agent"] == "StarterBot/1.0"
    # A header the request doesn't have is no value, not Granian's "-".
    assert line["request_id"] is None


def test_without_a_forwarded_header_the_address_is_the_peer(
    monkeypatch, capsys
) -> None:
    _configure(monkeypatch)

    log_request_builder(_access_log_fmt())(
        time.time(), time.perf_counter(), _request("/ping", "", {}), 200
    )

    [line] = _lines(capsys)
    assert line["remote_addr"] == "10.0.1.5"
    assert line["query"] is None


def test_app_and_granian_logs_render_as_json(monkeypatch, capsys) -> None:
    _configure(monkeypatch, level="WARNING")

    logging.getLogger("_granian").warning("Respawning worker-%s", 1)
    logging.getLogger("invenio_rdm_starter.views").info("not shown below WARNING")
    structlog.get_logger("invenio_rdm_starter").warning("degraded", record_id="abc")

    lines = _lines(capsys)
    assert [line["event"] for line in lines] == ["Respawning worker-1", "degraded"]
    # Its arguments are in its message, not beside it.
    assert "positional_args" not in lines[0]
    assert lines[1]["record_id"] == "abc"
    assert logging.getLogger().level == logging.WARNING
    # The main process, which has no parent: no worker to name.
    assert "worker_pid" not in lines[0]


def test_debug_of_invenio_logger_stays_out(monkeypatch, capsys) -> None:
    """invenio-logging sets the "invenio" logger to DEBUG when the app loads;
    the handler's level keeps its debug messages out of the logs."""
    _configure(monkeypatch, level="WARNING")
    logging.getLogger("invenio").setLevel(logging.DEBUG)  # as invenio-logging

    logging.getLogger("invenio").debug("A resource error handler caught ...")
    logging.getLogger("invenio").warning("shown")

    assert [line["event"] for line in _lines(capsys)] == ["shown"]
