"""Tests for what the Starter shows of its own in a community's header."""

from pathlib import Path

import pytest
from flask import Flask
from jinja2 import FileSystemLoader

ROOT = Path(__file__).parents[3]
TEMPLATE = "invenio_communities/details/header_identifiers.html"


def _render(custom_fields: dict, community_type: str = "journal", **config) -> str:
    app = Flask(__name__)
    app.config.update(config)
    app.jinja_loader = FileSystemLoader(str(ROOT / "templates/semantic-ui"))
    community = {
        "custom_fields": custom_fields,
        "metadata": {"type": {"id": community_type}},
    }
    with app.test_request_context():
        return app.jinja_env.get_template(TEMPLATE).render(
            community_ui=community, config=app.config
        )


def test_a_journal_shows_its_issn_linked_to_its_works():
    html = _render({"rs:issn": "2475-9066"})

    assert '<a href="/containers/2475-9066">ISSN 2475-9066</a>' in html
    assert "barcode icon" in html


def test_without_container_pages_the_issn_is_text():
    html = _render({"rs:issn": "2475-9066"}, PIDBOX_CONTAINER_PROFILES=False)

    assert "ISSN 2475-9066" in html
    assert "<a " not in html


def test_a_community_without_an_identifier_shows_nothing():
    assert _render({}).strip() == ""


@pytest.mark.parametrize("community_type", ["blog", "journal"])
def test_a_blog_or_journal_without_an_issn_shows_its_doi(community_type):
    html = _render({"rs:doi": "10.59350/rzepa"}, community_type)

    assert (
        '<a href="https://doi.org/10.59350/rzepa" target="_blank" '
        'rel="noopener noreferrer">DOI 10.59350/rzepa</a>'
    ) in html


def test_the_issn_comes_before_the_doi():
    html = _render({"rs:issn": "2475-9066", "rs:doi": "10.21105/joss"})

    assert "ISSN 2475-9066" in html
    assert "DOI" not in html


@pytest.mark.parametrize("community_type", ["funder", "organization", None])
def test_another_community_does_not_show_its_doi(community_type):
    assert _render({"rs:doi": "10.59350/rzepa"}, community_type).strip() == ""
