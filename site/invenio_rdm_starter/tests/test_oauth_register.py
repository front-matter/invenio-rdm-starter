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
    assert views.oauth_get_user is invenio_rdm_starter._patched_oauth_get_user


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


def lookup(monkeypatch, by_identity, by_email):
    """oauth_get_user, where the identity and the email each find a user."""

    def fake(remote_app, user_info=None, access_token=None):
        return by_identity or (by_email if user_info.user.get("email") else None)

    monkeypatch.setattr(invenio_rdm_starter, "_orig_oauth_get_user", fake)
    info = UserInfo({"email": EMAIL}, "1", "github")
    return invenio_rdm_starter._patched_oauth_get_user(None, info)


@pytest.mark.parametrize(
    "by_identity, by_email, expected",
    [
        (None, CONFIRMED_USER, CONFIRMED_USER),
        (None, UNCONFIRMED_USER, None),
        (UNCONFIRMED_USER, None, UNCONFIRMED_USER),
        (None, None, None),
    ],
)
def test_an_unconfirmed_user_is_not_found_by_email(
    monkeypatch, by_identity, by_email, expected
):
    assert lookup(monkeypatch, by_identity, by_email) is expected
