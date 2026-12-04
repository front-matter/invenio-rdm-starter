"""The OpenAlex subject a search is for, for a header above its results.

A record's subjects link to a search for the records with that subject, as
``metadata.subjects.id:"https://openalex.org/subfields/3103"`` (an OpenAlex
domain, field, subfield or topic, in the subjects vocabulary the Starter
loads from app_data/vocabularies/subjects_openalex_*.yaml). The record search
(templates/semantic-ui/invenio_app_rdm/records/search.html) shows such a
search under a header with the subject's name, kind and OpenAlex ID, as a
community's pages show the community.

:func:`openalex_subject` is the template global ``starter_openalex_subject``,
through the ``invenio_base.finalize_app`` entry point
``invenio_rdm_starter_subjects``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import structlog
import yaml
from flask import Flask, current_app
from invenio_i18n import lazy_gettext as _
from invenio_records_resources.services.records.facets import NestedTermsFacet
from invenio_search.engine import dsl

#: A query that is only one OpenAlex subject: a domain, field or subfield by
#: its number, or a topic by its T ID.
SUBJECT_QUERY = re.compile(
    r'^\s*metadata\.subjects\.id:"?'
    r"(https://openalex\.org/(?:(?:domains|fields|subfields)/\d+|T\d+))"
    r'"?\s*$'
)

#: The kind of subject, by the part of the ID that says it.
KINDS = {
    "domains": _("Domain"),
    "fields": _("Field"),
    "subfields": _("Subfield"),
    "topics": _("Topic"),
}

log = structlog.get_logger().bind(service="subjects")


def subject_id(query: str | None) -> str | None:
    """The OpenAlex subject ID a query is for, or ``None``."""
    match = SUBJECT_QUERY.match(query or "")
    return match.group(1) if match else None


def kind_of(subject: str) -> str:
    """The kind of an OpenAlex subject ID: domains, fields, subfields, topics."""
    path = subject.removeprefix("https://openalex.org/")
    return path.split("/", 1)[0] if "/" in path else "topics"


def openalex_subject(query: str | None, read: Any = None) -> dict[str, Any] | None:
    """The OpenAlex subject a search is for, or ``None`` for another search.

    Returns ``{"id", "name", "kind"}``: the subject's name from the subjects
    vocabulary, or no name when it isn't there; ``kind`` the translated label.
    ``read(id)`` returns the vocabulary's entry (for tests).
    """
    id_ = subject_id(query)
    if id_ is None:
        return None
    name = None
    try:
        entry = (read or _read_subject)(id_)
        name = (entry or {}).get("subject")
    except Exception as error:  # noqa: BLE001 - no name: the header shows the ID
        log.warning("subject_not_read", id=id_, error=str(error))
    return {"id": id_, "name": name, "kind": KINDS[kind_of(id_)]}


class SubjectLabels:
    """Facet labels for OpenAlex subject IDs: their names in the subjects
    vocabulary. An ID the vocabulary doesn't have is labelled with itself.

    The names of the domains, fields and subfields come from the vocabulary's
    YAML files, which the instance loads the vocabulary from (``names``), read
    once; any other ID's from the subjects service (``read(ids)``, for
    tests). The search index alone isn't relied on: a facet labelled from it
    shows the IDs while it doesn't find them.
    """

    def __init__(self, read: Any = None, names: Any = None) -> None:
        """Read the names with ``names``, the entries with ``read``."""
        self.read = read
        self.names = names

    def __call__(self, ids: list[str]) -> dict[str, str]:
        """Return the label of each of ``ids``."""
        if not ids:
            return {}
        names = dict((self.names or _file_names)())
        missing = [id_ for id_ in ids if id_ not in names]
        if missing:
            try:
                entries = (self.read or _read_subjects)(missing)
            except Exception as error:  # noqa: BLE001 - the facet shows the IDs
                log.warning("subjects_not_read", error=str(error))
                entries = []
            names.update({e.get("id"): e.get("subject") for e in entries})
        return {id_: names.get(id_) or id_ for id_ in ids}


#: The vocabulary files with the subjects the facet labels.
NAME_FILES = (
    "subjects_openalex_domains.yaml",
    "subjects_openalex_fields.yaml",
    "subjects_openalex_subfields.yaml",
)

_names: dict[str, str] | None = None


def load_names(directory: Path) -> dict[str, str]:
    """The name of each subject in the vocabulary files in ``directory``."""
    names: dict[str, str] = {}
    for filename in NAME_FILES:
        path = directory / filename
        try:
            entries = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        except (OSError, yaml.YAMLError) as error:
            log.warning("subject_names_not_read", path=str(path), error=str(error))
            continue
        names.update(
            {
                entry["id"]: entry["subject"]
                for entry in entries
                if entry.get("id") and entry.get("subject")
            }
        )
    return names


def _file_names() -> dict[str, str]:
    """The names in the instance's vocabulary files, read once."""
    global _names
    if _names is None:
        _names = load_names(Path(current_app.instance_path) / "app_data/vocabularies")
    return _names


#: The IDs of OpenAlex fields and subfields, before their codes.
FIELD = "https://openalex.org/fields/"
SUBFIELD = "https://openalex.org/subfields/"

#: How many fields and subfields OpenAlex has: each facet level shows them all.
FIELDS = 26
SUBFIELDS = 252


def _code(id_: str) -> str:
    """The code at the end of an OpenAlex ID: 17 for fields/17."""
    return id_.rsplit("/", 1)[-1]


class OpenAlexSubjectsFacet(NestedTermsFacet):
    """The records' OpenAlex fields, each with its subfields, as a nested facet.

    Laid out as the resource types are: a field, and opened, the subfields in
    it. Both levels are among the record's subject IDs (metadata.subjects.id),
    where commonmeta writes a subfield followed by its field. A value is the
    codes -- ``17`` for Computer Science, ``17::1710`` for Information Systems
    in it -- rather than the IDs, which the filter puts back.

    A record can have subfields in several fields. Within a field, the subfields
    aggregation counts all of its records' subfields, those in other fields as
    well; only the field's own -- their code starts with the field's -- are
    shown. A subfield is in exactly one field, so its count is all the records
    in it. Each level is as large as OpenAlex has subfields, so that another
    field's subfields can't push out one of the field's own.
    """

    def __init__(self, **kwargs: Any) -> None:
        """Initialize the facet on the records' subject IDs."""
        kwargs.setdefault("value_labels", SubjectLabels())
        super().__init__(
            field="metadata.subjects.id",
            subfield="metadata.subjects.id",
            splitchar="::",
            **kwargs,
        )

    def get_aggregation(self) -> dsl.A:
        """The fields, and within each, the subfields."""
        return dsl.A(
            "terms",
            field=self._field,
            include=re.escape(FIELD) + "[0-9]+",
            size=FIELDS,
            aggs={
                "inner": dsl.A(
                    "terms",
                    field=self._subfield,
                    include=re.escape(SUBFIELD) + "[0-9]+",
                    size=SUBFIELDS,
                )
            },
        )

    def get_value(self, bucket: Any) -> str:
        """A bucket's value: the code of its field or subfield."""
        return _code(super().get_value(bucket))

    def get_label_mapping(self, buckets: Any) -> dict[str, str]:
        """The name of each bucket's field or subfield, by its code."""
        ids = [bucket.key for bucket in buckets]
        labels = self._value_labels(ids)
        return {_code(id_): labels[id_] for id_ in ids}

    def get_value_filter(self, parsed_value: tuple[str, list[str]]) -> dsl.Q:
        """The records in a field, or in some of its subfields."""
        field, subfields = parsed_value
        query = dsl.Q("term", **{self._field: FIELD + field})
        if subfields:
            query &= dsl.Q(
                "terms", **{self._subfield: [SUBFIELD + code for code in subfields]}
            )
        return query

    def get_values(
        self, data: Any, filter_values: list[str], key_prefix: str | None = None
    ) -> dict[str, Any]:
        """The buckets, a field's with only its own subfields."""
        values = super().get_values(data, filter_values, key_prefix=key_prefix)
        return _own_subfields(values)

    def get_labelled_values(
        self,
        data: Any,
        filter_values: list[str],
        bucket_label: bool = True,
        key_prefix: str | None = None,
    ) -> dict[str, Any]:
        """The labelled buckets, a field's with only its own subfields."""
        values = super().get_labelled_values(
            data, filter_values, bucket_label=bucket_label, key_prefix=key_prefix
        )
        return _own_subfields(values)


def _own_subfields(values: dict[str, Any]) -> dict[str, Any]:
    """Leave each field's bucket only the subfields in that field."""
    for bucket in values["buckets"]:
        if "inner" in bucket:
            bucket["inner"]["buckets"] = [
                inner
                for inner in bucket["inner"]["buckets"]
                if inner["key"].startswith(bucket["key"])
            ]
    return values


def _read_subjects(ids: list[str]) -> list[dict[str, Any]]:
    """The subjects vocabulary's entries for ``ids``."""
    from invenio_access.permissions import system_identity
    from invenio_records_resources.proxies import current_service_registry

    service = current_service_registry.get("subjects")
    return list(service.read_many(system_identity, ids, fields=["id", "subject"]).hits)


def _read_subject(id_: str) -> dict[str, Any]:
    """The subjects vocabulary's entry for ``id_``."""
    from invenio_access.permissions import system_identity
    from invenio_records_resources.proxies import current_service_registry

    return current_service_registry.get("subjects").read(system_identity, id_).to_dict()


def finalize_app(app: Flask) -> None:
    """Make ``starter_openalex_subject`` a template global."""
    app.add_template_global(openalex_subject, "starter_openalex_subject")
