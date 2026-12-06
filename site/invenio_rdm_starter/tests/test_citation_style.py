"""Tests for the patch of the citations' default style (invenio_rdm_starter)."""

import invenio_rdm_starter  # noqa: F401 - applies the patches
import pytest
from flask import Flask
from invenio_rdm_records.resources.serializers import csl


@pytest.mark.parametrize(
    ("asked", "default", "expected"),
    [
        (None, "apa", "apa"),
        (None, "ieee", "ieee"),
        ("vancouver", "apa", "vancouver"),
    ],
)
def test_a_citation_without_a_style_is_in_the_instance_style(
    monkeypatch, asked, default, expected
):
    styles = []
    monkeypatch.setattr(csl, "get_style_location", lambda style: styles.append(style))
    monkeypatch.setattr(csl, "get_citation_string", lambda *args: "A citation.")
    serializer = csl.StringCitationSerializer(url_args_retriever=(asked, None))
    monkeypatch.setattr(serializer, "dump_obj", lambda record: {})
    app = Flask(__name__)
    app.config["RDM_CITATION_STYLES_DEFAULT"] = default

    with app.app_context():
        text = serializer.serialize_object({"id": "abcde-12345", "links": {}})

    assert text == "A citation."
    assert styles == [expected]
