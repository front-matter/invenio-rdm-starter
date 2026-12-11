"""Tests for confirming new OAuth users and finding users by email."""

from types import SimpleNamespace

import invenio_rdm_starter
import pytest
from flask import Flask, request, session
from invenio_oauthclient.data import UserInfo
from invenio_oauthclient.remote_apps import OIDCRemoteApp
from invenio_rdm_starter.oidc import GitHubRemoteApp, OAuthClientRemoteApp

#: Confirmed straight away, without the register email.
CONFIRMED = {"auto_confirm": True, "send_register_msg": False}
#: Confirmed by the register email.
UNCONFIRMED = {"auto_confirm": False, "send_register_msg": True}
#: The branch's RemoteApp default, which confirms everyone.
APP_DEFAULT = {"auto_confirm": True, "send_register_msg": True}
EMAIL = "jane@example.org"


def remote_app(cls, name):
    return cls(
        name=name,
        server_metadata="https://orcid.org/.well-known/openid-configuration",
        client_id="APP-1",
        client_secret="secret",
        scope="openid",
    )


def test_the_login_views_are_patched():
    import invenio_oauthclient.views.common as views

    assert views.oauth_register is invenio_rdm_starter._patched_oauth_register


@pytest.fixture
def register_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(
        invenio_rdm_starter,
        "_orig_oauth_register",
        lambda *args, signup_options, **kwargs: calls.append(signup_options),
    )
    return calls


def register(cls, name, typed, sent, from_session=False, options=None):
    """Register as the callback (from_session=False) or the signup form does."""
    app = Flask(__name__)
    app.secret_key = "test"
    with app.test_request_context(f"/oauth/signup/{name}"):
        request.view_args = {"remote_app": remote_app(cls, name)}
        form = SimpleNamespace(email=SimpleNamespace(data=typed))
        if from_session:
            session[f"{name}_userinfo"] = SimpleNamespace(user={"email": sent})
            user_info = {}
        else:
            user_info = {"email": sent}
        invenio_rdm_starter._patched_oauth_register(
            form, user_info, signup_options=dict(options or {})
        )


@pytest.mark.parametrize("from_session", [False, True])
@pytest.mark.parametrize(
    "cls, name, typed, sent, expected",
    [
        (OAuthClientRemoteApp, "keycloak", EMAIL, EMAIL, CONFIRMED),
        (GitHubRemoteApp, "github", EMAIL, EMAIL, CONFIRMED),
        # an address changed on the signup form, or none sent, is confirmed by email
        (OAuthClientRemoteApp, "keycloak", "other@example.org", EMAIL, UNCONFIRMED),
        (GitHubRemoteApp, "github", EMAIL, "", UNCONFIRMED),
        (OAuthClientRemoteApp, "orcid", EMAIL, "", UNCONFIRMED),
        # the branch's own app passes on unverified addresses
        (OIDCRemoteApp, "keycloak", EMAIL, EMAIL, UNCONFIRMED),
    ],
)
@pytest.mark.parametrize("options", [{}, APP_DEFAULT])
def test_only_an_address_the_remote_app_verified_is_confirmed(
    register_calls, cls, name, typed, sent, expected, from_session, options
):
    register(cls, name, typed, sent, from_session, options)

    assert register_calls == [expected]


def test_the_confirmed_address_may_differ_in_case(register_calls):
    register(GitHubRemoteApp, "github", "Jane@Example.org", "jane@example.org")

    assert register_calls == [CONFIRMED]


CONFIRMED_USER = SimpleNamespace(confirmed_at="2026-11-11")
UNCONFIRMED_USER = SimpleNamespace(confirmed_at=None)


def match(monkeypatch, remote, by_email):
    """resolve_matching_user, where the branch's email lookup finds by_email."""
    from invenio_oauthclient.remote_apps.base import RemoteApp

    monkeypatch.setattr(
        RemoteApp, "resolve_matching_user", lambda self, *a, **kw: by_email
    )
    info = UserInfo({"email": EMAIL}, "1", remote.name)
    return remote.resolve_matching_user(info, access_token="token")


@pytest.mark.parametrize(
    "remote",
    [
        remote_app(OAuthClientRemoteApp, "orcid"),
        remote_app(GitHubRemoteApp, "github"),
    ],
    ids=["oidc", "github"],
)
@pytest.mark.parametrize(
    "by_email, expected",
    [
        (CONFIRMED_USER, CONFIRMED_USER),
        (UNCONFIRMED_USER, None),
        (None, None),
    ],
)
def test_an_unconfirmed_user_is_not_found_by_email(
    monkeypatch, remote, by_email, expected
):
    assert match(monkeypatch, remote, by_email) is expected


def issuer_app(**kwargs):
    return OAuthClientRemoteApp(
        name="authentik", client_id="APP-1", client_secret="secret", **kwargs
    )


@pytest.mark.parametrize(
    "issuer",
    [
        "https://auth.example.org/application/o/starter",
        "https://auth.example.org/application/o/starter/",
    ],
)
def test_a_trailing_slash_on_the_issuer_is_dropped(issuer):
    app = issuer_app(issuer=issuer)

    assert app.server_metadata_url == (
        "https://auth.example.org/application/o/starter/"
        ".well-known/openid-configuration"
    )


def test_server_metadata_overrides_the_issuer():
    url = "https://other.example/.well-known/openid-configuration"

    assert issuer_app(server_metadata=url).server_metadata_url == url
