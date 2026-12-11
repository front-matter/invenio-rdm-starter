"""InvenioRDM Starter.

Importing the package patches invenio-oauthclient's login views, below, and
the default style of invenio-rdm-records' citations: every module of it is
imported from its config (invenio_config.module), so the patches are in place
before the app handles a request.
"""

import invenio_oauthclient.views.common as _oauthclient_views
import invenio_rdm_records.resources.serializers.csl as _csl
from flask import current_app, request, session

# The invenio-oauthclient authlib branch registers new users with the remote
# app's signup_options, which default to auto_confirm=True for every app: a
# user would be confirmed whatever the remote app said about the address, or
# whatever address they typed on the signup form. Confirm a new user only when
# the remote app vouches for the address, and otherwise have Flask-Security
# send the register email, for the user to confirm it.
#
# The app vouches for it when it has email_verified (OAuthClientRemoteApp and
# GitHubRemoteApp pass on verified addresses only; invenio_rdm_starter.oidc)
# and the address registered is the one it sent. The signup form lets the user
# type or change the address; one that differs is confirmed by email.
#
# The branch's views/common.py imports oauth_register by name, so it is
# replaced there. Matching a login to an unconfirmed account by email is
# turned off in the remote apps, invenio_rdm_starter.oidc.ConfirmedEmailMatch.
_orig_oauth_register = _oauthclient_views.oauth_register


def _provider_email(remote_app, user_info: dict | None) -> str | None:
    """The email address the remote app sent for this login."""
    if user_info:
        # The callback registers straight from the remote app's user info.
        return user_info.get("email")
    # The signup form keeps the remote app's user info in the session.
    info = session.get(f"{remote_app.name}_userinfo")
    return getattr(info, "user", {}).get("email")


def _patched_oauth_register(form, user_info=None, *args, signup_options=None, **kwargs):
    """Register an OAuth user, confirmed if the remote app verified the email."""
    remote_app = (request.view_args or {}).get("remote_app")
    verified = False
    if getattr(remote_app, "email_verified", False):
        email = _provider_email(remote_app, user_info)
        # Flask-Security normalizes the address on the form.
        verified = bool(email) and email.lower() == (form.email.data or "").lower()
    signup_options = {
        **(signup_options or {}),
        "auto_confirm": verified,
        "send_register_msg": not verified,
    }
    return _orig_oauth_register(
        form, user_info, *args, signup_options=signup_options, **kwargs
    )


_oauthclient_views.oauth_register = _patched_oauth_register


# invenio-rdm-records' StringCitationSerializer formats a record's citation in
# harvard-cite-them-right when a request names no style
# (/api/records/<id> with Accept: text/x-bibliography): a default fixed in the
# class, not the instance's RDM_CITATION_STYLES_DEFAULT, which the landing
# page's citation box and the citation and reference lists use. Read that
# instead.
_SERIALIZER_DEFAULT_STYLE = _csl.StringCitationSerializer._default_style


def _default_citation_style(self):
    """The instance's citation style, for a citation that names none."""
    return current_app.config.get(
        "RDM_CITATION_STYLES_DEFAULT", _SERIALIZER_DEFAULT_STYLE
    )


_csl.StringCitationSerializer._default_style = property(_default_citation_style)
