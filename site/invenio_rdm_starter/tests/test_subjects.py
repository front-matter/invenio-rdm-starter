"""Tests for the header of a search for one OpenAlex subject."""

from importlib.metadata import entry_points
from pathlib import Path

import pytest
from invenio_rdm_starter import subjects

FIELD17 = "https://openalex.org/fields/17"
ROOT = Path(__file__).parents[3]
TEMPLATE = (
    Path(__file__).parents[3]
    / "templates/semantic-ui/invenio_app_rdm/records/search.html"
)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (
            'metadata.subjects.id:"https://openalex.org/subfields/3103"',
            "https://openalex.org/subfields/3103",
        ),
        (
            'metadata.subjects.id:"https://openalex.org/T10039"',
            "https://openalex.org/T10039",
        ),
        (
            "metadata.subjects.id:https://openalex.org/fields/31",
            "https://openalex.org/fields/31",
        ),
        (
            ' metadata.subjects.id:"https://openalex.org/domains/2" ',
            "https://openalex.org/domains/2",
        ),
        # Anything else is another search, without a header.
        ('metadata.subjects.id:"https://openalex.org/subfields/3103" AND x', None),
        ('metadata.subjects.id:"http://example.org/3103"', None),
        ("astronomy", None),
        ("", None),
        (None, None),
    ],
)
def test_a_search_for_one_openalex_subject_is_recognized(query, expected):
    assert subjects.subject_id(query) == expected


def test_the_subject_is_named_from_the_vocabulary():
    entries = {
        "https://openalex.org/subfields/3103": {
            "subject": "Astronomy and Astrophysics",
            "scheme": "Subfields",
        }
    }

    subject = subjects.openalex_subject(
        'metadata.subjects.id:"https://openalex.org/subfields/3103"',
        read=entries.get,
    )

    assert subject["id"] == "https://openalex.org/subfields/3103"
    assert subject["name"] == "Astronomy and Astrophysics"
    assert str(subject["kind"]) == "Subfield"


def test_a_topic_is_a_topic_and_a_subject_not_found_has_no_name():
    def unreadable(id_):
        raise LookupError(id_)

    subject = subjects.openalex_subject(
        'metadata.subjects.id:"https://openalex.org/T10039"', read=unreadable
    )

    assert subject["name"] is None
    assert str(subject["kind"]) == "Topic"


def test_another_search_has_no_subject():
    assert subjects.openalex_subject("astronomy", read=lambda id_: {}) is None


def test_the_template_global_is_registered_and_used():
    hooks = {
        ep.name: ep.value for ep in entry_points(group="invenio_base.finalize_app")
    }
    template = TEMPLATE.read_text()

    assert (
        hooks["invenio_rdm_starter_subjects"]
        == "invenio_rdm_starter.subjects:finalize_app"
    )
    assert 'starter_openalex_subject(request.args.get("q"))' in template
    assert "page-subheader-outer" in template
    # The subject's metrics, counted by its ID, as a community's pages have them.
    assert 'metrics_id="subject-metrics"' in template
    assert "metrics_query='metadata.subjects.id:\"' ~ subject.id" in template
    assert "invenio_pidbox/records_metrics.html" in template
    assert "InvenioAppRdm.Search" in template


def test_the_subjects_facet_replaces_fields_and_subject():
    from invenio_rdm_starter import config

    assert "fields" not in config.RDM_FACETS
    assert isinstance(
        config.RDM_FACETS["subjects"]["facet"], subjects.OpenAlexSubjectsFacet
    )
    assert config.RDM_FACETS["subjects"]["ui"]["childAgg"]
    for search in (config.RDM_SEARCH, config.RDM_SEARCH_DRAFTS):
        assert "subjects" in search["facets"]
        assert "fields" not in search["facets"]
        assert "subject" not in search["facets"]


def test_the_subjects_facet_aggregates_fields_then_subfields():
    facet = subjects.OpenAlexSubjectsFacet(label="Subjects")

    assert facet.get_aggregation().to_dict() == {
        "terms": {
            "field": "metadata.subjects.id",
            "include": r"https://openalex\.org/fields/[0-9]+",
            "size": 26,
        },
        "aggs": {
            "inner": {
                "terms": {
                    "field": "metadata.subjects.id",
                    "include": r"https://openalex\.org/subfields/[0-9]+",
                    "size": 252,
                }
            }
        },
    }


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (["17"], {"term": {"metadata.subjects.id": "https://openalex.org/fields/17"}}),
        (
            ["17::1710", "17::1712"],
            {
                "bool": {
                    "must": [
                        {"term": {"metadata.subjects.id": FIELD17}},
                        {
                            "terms": {
                                "metadata.subjects.id": [
                                    "https://openalex.org/subfields/1710",
                                    "https://openalex.org/subfields/1712",
                                ]
                            }
                        },
                    ]
                }
            },
        ),
        (
            ["17", "33"],
            {
                "bool": {
                    "should": [
                        {"term": {"metadata.subjects.id": FIELD17}},
                        {
                            "term": {
                                "metadata.subjects.id": (
                                    "https://openalex.org/fields/33"
                                )
                            }
                        },
                    ]
                }
            },
        ),
    ],
)
def test_the_subjects_facet_filters_by_codes(values, expected):
    facet = subjects.OpenAlexSubjectsFacet(label="Subjects")

    assert facet.add_filter(values).to_dict() == expected


def test_the_subjects_facet_shows_a_fields_own_subfields(monkeypatch):
    from invenio_search.engine import dsl

    monkeypatch.setattr(
        subjects.SubjectLabels,
        "__call__",
        lambda self, ids: {id_: f"name of {id_.rsplit('/', 1)[1]}" for id_ in ids},
    )
    facet = subjects.OpenAlexSubjectsFacet(label="Subjects")
    # A record in Computer Science and Sociology: field 17's subfields
    # aggregation counts the record's 3312 too.
    data = dsl.AttrDict(
        {
            "buckets": [
                {
                    "key": FIELD17,
                    "doc_count": 3,
                    "inner": {
                        "buckets": [
                            {
                                "key": "https://openalex.org/subfields/1710",
                                "doc_count": 2,
                            },
                            {
                                "key": "https://openalex.org/subfields/3312",
                                "doc_count": 1,
                            },
                            {
                                "key": "https://openalex.org/subfields/1712",
                                "doc_count": 1,
                            },
                        ]
                    },
                }
            ]
        }
    )

    values = facet.get_labelled_values(data, ["17::1710"])

    assert values == {
        "label": "Subjects",
        "buckets": [
            {
                "key": "17",
                "doc_count": 3,
                "label": "name of 17",
                "is_selected": False,
                "inner": {
                    "buckets": [
                        {
                            "key": "1710",
                            "doc_count": 2,
                            "label": "name of 1710",
                            "is_selected": True,
                        },
                        {
                            "key": "1712",
                            "doc_count": 1,
                            "label": "name of 1712",
                            "is_selected": False,
                        },
                    ]
                },
            }
        ],
    }
    assert [
        b["key"] for b in facet.get_values(data, [])["buckets"][0]["inner"]["buckets"]
    ] == ["1710", "1712"]


def test_a_field_is_labelled_with_its_name():
    entries = [{"id": "https://openalex.org/fields/17", "subject": "Computer Science"}]
    labels = subjects.SubjectLabels(read=lambda ids: entries, names=dict)(
        ["https://openalex.org/fields/17", "https://openalex.org/fields/99"]
    )

    assert labels == {
        "https://openalex.org/fields/17": "Computer Science",
        "https://openalex.org/fields/99": "https://openalex.org/fields/99",
    }


def test_fields_and_subfields_are_labelled_from_the_vocabulary_files():
    read = []
    names = subjects.load_names(ROOT / "app_data/vocabularies")
    labels = subjects.SubjectLabels(
        read=lambda ids: read.extend(ids) or [], names=lambda: names
    )(["https://openalex.org/fields/17", "https://openalex.org/subfields/1710"])

    assert labels == {
        "https://openalex.org/fields/17": "Computer Science",
        "https://openalex.org/subfields/1710": "Information Systems",
    }
    # Nothing is left to read from the search index.
    assert read == []


def test_a_missing_vocabulary_file_leaves_the_names_out(tmp_path):
    assert subjects.load_names(tmp_path) == {}
