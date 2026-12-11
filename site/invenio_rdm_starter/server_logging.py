"""Structlog for the web server, Granian.

Granian sets up logging itself, in its main process and again in each worker,
from the dictConfig in granian-logging.json (GRANIAN_LOG_CONFIG in the
Dockerfile). That file names :func:`console_handler` as its one handler, so the
root logger, Granian's own and its access log all render through structlog, as
JSON in production and for the console with INVENIO_DEBUG.

Celery's workers are set up the same way by celery_logging.py.
"""

import logging
import multiprocessing
import os
import re
from typing import Any

import structlog
from structlog.typing import EventDict, WrappedLogger
from structlog_sentry import SentryProcessor

from .sentry import report_service_warnings

#: Granian's access logger. Its records carry the request as a dict in args.
ACCESS_LOGGER = "granian.access"

# How Granian's access log format names a request header: %(header{name})s.
# The header's value is in args as _h0, _h1, ... in the order they appear;
# the record's message has the names replaced by those keys.
_HEADER_RE = re.compile(r"%\(header\{([^}]+)\}\)s")


def _access_log_headers() -> list[str]:
    """The request headers Granian's access log format names, in its order.

    From GRANIAN_LOG_ACCESS_FMT, the setting Granian reads its format from
    (Dockerfile).
    """
    fmt = os.environ.get("GRANIAN_LOG_ACCESS_FMT", "")
    return [name.strip().lower() for name in _HEADER_RE.findall(fmt)]


def _access_fields(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    """Turn a Granian access log record into the fields of a request event.

    The record's message is its format filled in, which says nothing a log
    search can use; its args, which the formatter passes on as
    positional_args, hold the request itself. The fields are those Gunicorn's
    access log had, less bytes_sent, which Granian doesn't report.

    Any other record's positional_args are dropped: its message has them.
    """
    args = event_dict.pop("positional_args", None)
    record = event_dict.get("_record")
    if record is None or record.name != ACCESS_LOGGER or not isinstance(args, dict):
        return event_dict
    headers = {
        name: args.get(f"_h{idx}") for idx, name in enumerate(_access_log_headers())
    }

    def header(name: str) -> str | None:
        value = headers.get(name)
        # Granian writes "-" for a header the request doesn't have.
        return None if value in (None, "-", "") else value

    event_dict["event"] = "request"
    event_dict["method"] = args.get("method")
    event_dict["path"] = args.get("path")
    event_dict["query"] = args.get("query_string") or None
    event_dict["status"] = args.get("status")
    dt_ms = args.get("dt_ms")
    event_dict["duration_ms"] = round(dt_ms, 2) if dt_ms is not None else None
    event_dict["remote_addr"] = header("x-forwarded-for") or args.get("addr")
    event_dict["user_agent"] = header("user-agent")
    event_dict["request_id"] = header("x-request-id")
    return event_dict


def _add_worker_pid(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    """Say which of Granian's workers logged the event.

    Granian's main process has no parent process of its own, and gets none.
    """
    if multiprocessing.parent_process() is not None:
        event_dict.setdefault("worker_pid", os.getpid())
    return event_dict


def console_handler() -> logging.Handler:
    """Configure structlog and return the handler that renders through it.

    Called by logging.config.dictConfig, in Granian's main process and in
    each worker it starts, for the handler granian-logging.json names. It
    sets the log levels too: the file gives the root logger none, so the
    level set here is the one it keeps.
    """
    log_level_name = os.environ.get("INVENIO_LOGGING_CONSOLE_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_name, logging.INFO)
    debug_mode = os.environ.get("INVENIO_DEBUG", "false").lower() == "true"

    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        _add_worker_pid,
        structlog.processors.TimeStamper(fmt="iso"),
        # Before the renderers: SentryProcessor needs the exception itself
        # (exc_info) to send its traceback, not the rendered text.
        report_service_warnings,
        SentryProcessor(event_level=logging.ERROR),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.ExceptionRenderer(),
    ]

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    if debug_mode:
        renderer: Any = structlog.dev.ConsoleRenderer()
    else:
        renderer = structlog.processors.JSONRenderer()

    logging.getLogger().setLevel(log_level)
    # Suppress handled exceptions logged at DEBUG by invenio's resource layer
    # (e.g. LogoNotFoundError, which is a normal 404 — not an application error)
    logging.getLogger("invenio").setLevel(max(log_level, logging.INFO))
    # Suppress noisy but harmless urllib3 connection pool full warnings
    logging.getLogger("urllib3.connectionpool").setLevel(logging.ERROR)
    # Suppress third-party deprecation warnings (marshmallow, pyparsing, …)
    # unless running in debug mode; they are noise in production logs
    if not debug_mode:
        logging.getLogger("py.warnings").setLevel(logging.ERROR)

    handler = logging.StreamHandler()  # stderr
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                renderer,
            ],
            foreign_pre_chain=[*shared_processors, _access_fields],
            # The access log's request, for _access_fields.
            pass_foreign_args=True,
        )
    )
    # The level is the handler's too: invenio-logging sets the "invenio"
    # logger to DEBUG ("the handlers' responsibility") when the app loads,
    # whose records would otherwise all reach this handler.
    handler.setLevel(log_level)
    return handler
