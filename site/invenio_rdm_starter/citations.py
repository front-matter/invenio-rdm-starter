"""A page of a record's citations or references, for the record page's pagers.

The works citing a record are kept by invenio-pidbox in ``pidbox_relations``,
not in the record. An award's citations are the publications it funded, the
works whose funding names its grant (``HasGrant``, as the commonmeta store
links them); its its references are its own list, in its metadata
(``invenio_pidbox.graph``). The record page
(templates/semantic-ui/invenio_app_rdm/records/details/details.html) shows
each a page at a time (``STARTER_CITATIONS_PAGE_SIZE``): the citations newest
first, the references in their order. Each work invenio-pidbox's Read works
job has read is rendered from its CSL JSON, in the instance's citation style
and the reader's language; any other is shown by its DOI, or a reference by
the text deposited for it.

The first page, or the one its ``citations_page`` or ``references_page`` asks
for, comes with the record page. Its pager fetches the others from
``/records/<pid_value>/citations?page=N`` and ``.../references?page=N``: one
page as HTML, rendered by the same macro (``show_paged``), which replaces the
one shown.
"""

from __future__ import annotations

from typing import Any

import structlog
from flask import current_app, g, render_template, request
from flask_babel import get_locale
from invenio_pidbox import graph
from invenio_rdm_records.proxies import current_rdm_records_service

#: What commonmeta writes into a reference deposited without text -- a URL or
#: a DOI and nothing else -- because InvenioRDM requires one.
PLACEHOLDER_REFERENCE = "Unknown title"

TEMPLATE = "invenio_rdm_starter/citations.html"
REFERENCES_TEMPLATE = "invenio_rdm_starter/references.html"

#: The resource type of the records whose citations are the publications they
#: funded.
AWARD_TYPE = "award"

log = structlog.get_logger().bind(service="citations")


def page_number(value: Any) -> int:
    """The page a request asks for: 1 for none or one that isn't a number."""
    try:
        return max(int(value), 1)
    except TypeError, ValueError:
        return 1


def reader_locale() -> str | None:
    """The reader's language, which a citation is rendered in."""
    try:
        locale = get_locale()
    except Exception:  # noqa: BLE001 - outside a request: the default
        return None
    return str(locale).replace("_", "-") if locale else None


def _pages(total: int, page: Any, size: int) -> tuple[int, int]:
    """The pages there are, and the one asked for clamped to them."""
    pages = max((total + size - 1) // size, 1)
    return pages, min(page_number(page), pages)


def citation_count(doi: str | None) -> int:
    """How many works cite the record with ``doi``."""
    return graph.count_citations(doi) if doi else 0


def citations_page(
    doi: str | None, page: Any, size: int | None = None
) -> dict[str, Any]:
    """One page of a record's citations and what its pager needs.

    ``{"entries", "page", "pages", "total", "size", "first"}``: the entries
    of the page, numbered from ``first``, the page clamped to those there are.
    """
    size = size or current_app.config["STARTER_CITATIONS_PAGE_SIZE"]
    total = citation_count(doi)
    pages, page = _pages(total, page, size)
    entries: list[dict[str, Any]] = []
    if total:
        entries, _total = graph.read_citations(doi, page, size, locale=reader_locale())
        if not entries:
            log.warning("citations page empty", doi=doi, page=page, total=total)

    return {
        "entries": entries,
        "page": page,
        "pages": pages,
        "total": total,
        "size": size,
        "first": (page - 1) * size + 1,
    }


def publication_count(doi: str | None) -> int:
    """How many works the award with ``doi`` funded."""
    return graph.count_publications(doi) if doi else 0


def publications_page(
    doi: str | None, page: Any, size: int | None = None
) -> dict[str, Any]:
    """One page of the works an award funded, newest first, as for citations."""
    size = size or current_app.config["STARTER_CITATIONS_PAGE_SIZE"]
    total = publication_count(doi)
    pages, page = _pages(total, page, size)
    entries: list[dict[str, Any]] = []
    if total:
        entries, _total = graph.read_publications(
            doi, page, size, locale=reader_locale()
        )
        if not entries:
            log.warning("publications page empty", doi=doi, page=page, total=total)
    return {
        "entries": entries,
        "page": page,
        "pages": pages,
        "total": total,
        "size": size,
        "first": (page - 1) * size + 1,
    }


def is_award(record: dict[str, Any] | None) -> bool:
    """Whether ``record`` (a record's data, or its ``record_ui``) is an award."""
    metadata = (record or {}).get("metadata") or {}
    return (metadata.get("resource_type") or {}).get("id") == AWARD_TYPE


def record_doi(record: dict[str, Any] | None) -> str | None:
    """A record's DOI, or None."""
    return (((record or {}).get("pids") or {}).get("doi") or {}).get("identifier")


def record_citation_count(record: dict[str, Any] | None) -> int:
    """How many works cite ``record``; for an award, the works it funded."""
    doi = record_doi(record)
    return publication_count(doi) if is_award(record) else citation_count(doi)


def record_citations_page(
    record: dict[str, Any] | None, page: Any, size: int | None = None
) -> dict[str, Any]:
    """One page of ``record``'s citations; for an award, the works it funded."""
    doi = record_doi(record)
    if is_award(record):
        return publications_page(doi, page, size)
    return citations_page(doi, page, size)


def references_page(
    references: list[dict[str, Any]] | None, page: Any, size: int | None = None
) -> dict[str, Any]:
    """One page of a record's references, in their order, as for citations."""
    size = size or current_app.config["STARTER_CITATIONS_PAGE_SIZE"]
    references = [entry for entry in references or [] if isinstance(entry, dict)]
    total = len(references)
    pages, page = _pages(total, page, size)
    first = (page - 1) * size
    entries = [
        _without_placeholder(entry)
        for entry in graph.read_references(
            references[first : first + size], locale=reader_locale()
        )
    ]
    return {
        "entries": entries,
        "page": page,
        "pages": pages,
        "total": total,
        "size": size,
        "first": first + 1,
    }


def _without_placeholder(entry: dict[str, Any]) -> dict[str, Any]:
    """The reference without commonmeta's "Unknown title": the list shows its
    URL or DOI alone, as it does a citation not formatted yet."""
    if (entry.get("reference") or "").strip() == PLACEHOLDER_REFERENCE:
        return {**entry, "reference": ""}
    return entry


def default_community_slug(record: Any) -> str | None:
    """The slug of the record's default community, which its links search."""
    community = record.parent.communities.default
    return getattr(community, "slug", None) if community else None


def record_citations(pid_value: str) -> tuple[str, int]:
    """One page of the published record's citations, an award's publications,
    as HTML."""
    item = current_rdm_records_service.read(g.identity, pid_value)
    return (
        render_template(
            TEMPLATE,
            citations=record_citations_page(item.data, request.args.get("page")),
            record_id=item.id,
            community_slug=default_community_slug(item._record),
        ),
        200,
    )


def record_references(pid_value: str) -> tuple[str, int]:
    """One page of the published record's references, as HTML."""
    item = current_rdm_records_service.read(g.identity, pid_value)
    references = (item.data.get("metadata") or {}).get("references")
    return (
        render_template(
            REFERENCES_TEMPLATE,
            references=references_page(references, request.args.get("page")),
            record_id=item.id,
            community_slug=default_community_slug(item._record),
        ),
        200,
    )
