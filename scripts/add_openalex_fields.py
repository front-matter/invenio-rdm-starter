"""Add the OpenAlex field of each subfield to the records that don't have it.

commonmeta writes a record's OpenAlex subfield followed by the field it is in --
subfield 1710, Information Systems, is in field 17, Computer Science, as its
code says -- so that a record can be found by its field: the Fields facet
(invenio_rdm_starter.config) and a search for
metadata.subjects.id:"https://openalex.org/fields/17". Records written before
commonmeta-py 0.321 and commonmeta-rs 0.13.6 have the subfield only. This adds
each missing field right after the subfield that brings it, as commonmeta does.

The record is changed in place, a new revision of it, and reindexed: not
edited and republished, so there is no new version and the DOI is not
re-registered. The OECD fields of science a record may carry, which
commonmeta no longer adds, are left as they are.

Only the latest version of a record is changed: it is the one search finds.

A record with a draft open -- an edit not yet published -- is reported and left
alone: publishing the draft would write its own subjects over the ones added
here. Run the script again once it has been published or discarded.

Run inside the instance, from its directory (the image's working directory):

    invenio shell scripts/add_openalex_fields.py                 # report only
    APPLY=1 LIMIT=10 invenio shell scripts/add_openalex_fields.py
    APPLY=1 invenio shell scripts/add_openalex_fields.py

Options come from the environment rather than the command line: `invenio shell`
hands its arguments to IPython, which parses them as its own.

Start with a limit, and look at a changed record before letting it loose on all
of them.
"""

import os

from invenio_access.permissions import system_identity
from invenio_db import db
from invenio_rdm_records.proxies import current_rdm_records_service as service
from invenio_rdm_records.records.api import RDMDraft, RDMRecord
from invenio_search.engine import dsl

SUBFIELD = "https://openalex.org/subfields/"
FIELD = "https://openalex.org/fields/"


def with_fields(subjects: list[dict]) -> list[dict]:
    """The subjects, each OpenAlex subfield followed by its field, once."""
    have = {s.get("id") for s in subjects if (s.get("id") or "").startswith(FIELD)}
    result = []
    for subject in subjects:
        result.append(subject)
        id_ = subject.get("id") or ""
        if id_.startswith(SUBFIELD):
            field = FIELD + id_.removeprefix(SUBFIELD)[:2]
            if field not in have:
                have.add(field)
                result.append({"id": field})
    return result


def candidates(limit: int | None) -> list[str]:
    """The id of each record with a field missing, all collected up front.

    The scan's scroll is kept open only minutes between pages, and changing a
    page of records one by one takes longer: a scan read alongside the changes
    fails with "No search context found". So the ids are read first, then the
    records changed.
    """
    found = []
    # The records with at least one OpenAlex subfield.
    with_subfield = dsl.Q("prefix", **{"metadata.subjects.id": SUBFIELD})
    for hit in service.scan(system_identity, extra_filter=with_subfield):
        subjects = hit.get("metadata", {}).get("subjects", [])
        ids = [s.get("id") for s in subjects]
        if len(with_fields([{"id": i} for i in ids])) == len(ids):
            continue
        found.append(hit["id"])
        if limit and len(found) >= limit:
            break
    return found


apply = os.environ.get("APPLY") == "1"
limit = int(os.environ["LIMIT"]) if os.environ.get("LIMIT") else None
counts = {"changed": 0, "would_change": 0, "draft_open": 0, "failed": 0}

recids = candidates(limit)
print(f"{len(recids)} records with a field missing")
for recid in recids:
    try:
        record = RDMRecord.pid.resolve(recid)
        stored = list(record.metadata.get("subjects", []))
        added = [s["id"] for s in with_fields(stored) if s not in stored]
        if not added:
            continue
        draft = RDMDraft.model_cls.query.filter_by(id=record.id).one_or_none()
        if draft is not None and not draft.is_deleted:
            counts["draft_open"] += 1
            print(f"draft open, left alone: {recid}")
            continue
        if not apply:
            counts["would_change"] += 1
            print(f"would add to {recid}: {', '.join(added)}")
            continue
        record.metadata["subjects"] = with_fields(stored)
        record.commit()
        db.session.commit()
        service.indexer.index(record)
        counts["changed"] += 1
        print(f"added to {recid}: {', '.join(added)}")
    except Exception as error:  # noqa: BLE001 - reported, the run goes on
        db.session.rollback()
        counts["failed"] += 1
        print(f"failed {recid}: {error}")

print(counts if apply else {**counts, "note": "report only; APPLY=1 to change"})
