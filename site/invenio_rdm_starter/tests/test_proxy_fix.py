"""Tests for the client and scheme taken from the proxy in front of Granian."""

import pytest
from invenio_rdm_starter.config import PROXYFIX_CONFIG
from werkzeug.middleware.proxy_fix import ProxyFix


def _forwarded(**headers: str) -> dict:
    """The environ the app sees for a request the proxy forwarded."""
    seen: dict = {}

    def app(environ, start_response):
        seen.update(environ)
        start_response("204 No Content", [])
        return []

    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/",
        "SERVER_NAME": "web",
        "SERVER_PORT": "5000",
        "REMOTE_ADDR": "10.0.1.5",
        "wsgi.url_scheme": "http",
        **headers,
    }
    ProxyFix(app, **PROXYFIX_CONFIG)(environ, lambda status, headers: None)
    return seen


def test_a_forwarded_request_is_the_clients() -> None:
    """https, from the client's address, not a proxy's.

    Traefik appended the client's address, Caddy Traefik's.
    """
    seen = _forwarded(
        HTTP_X_FORWARDED_PROTO="https",
        HTTP_X_FORWARDED_FOR="203.0.113.7, 10.0.1.4",
    )

    assert seen["wsgi.url_scheme"] == "https"
    assert seen["REMOTE_ADDR"] == "203.0.113.7"


@pytest.mark.parametrize(
    "header",
    [
        # The client sent its own X-Forwarded-For; Traefik appended the
        # address it saw, Caddy Traefik's.
        "198.51.100.1, 203.0.113.7, 10.0.1.4",
        "198.51.100.1, 198.51.100.2, 203.0.113.7, 10.0.1.4",
    ],
)
def test_a_client_cannot_choose_its_address(header: str) -> None:
    seen = _forwarded(HTTP_X_FORWARDED_FOR=header)

    assert seen["REMOTE_ADDR"] == "203.0.113.7"
