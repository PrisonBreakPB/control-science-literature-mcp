"""Bounded OpenAlex paper search."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from .constants import (
    DEFAULT_LANGUAGE,
    DEFAULT_PUBLICATION_TYPE,
    DEFAULT_RESULTS,
    MAX_ABSTRACT_CHARS,
    MAX_ABSTRACT_WORDS,
    MAX_QUERY_CHARS,
    MAX_RESPONSE_BYTES,
    MAX_RESULTS,
    OPENALEX_WORKS_URL,
    REQUEST_TIMEOUT_SECONDS,
    VALID_PUBLICATION_TYPES,
    VALID_SORTS,
)
from .profiles import JournalConfigurationError, effective_source_ids

_LANGUAGE_PATTERN = re.compile(r"^[a-z]{2,3}$")
_MAX_TITLE_CHARS = 600
_MAX_VENUE_CHARS = 300
_MAX_IDENTIFIER_CHARS = 500
_MAX_AUTHOR_NAME_CHARS = 200
_MAX_AUTHORS = 20
_MIN_YEAR = 1800


class InvalidSearchArguments(ValueError):
    """Raised when a search argument is outside the supported bounds."""


def search_papers(
    query: str,
    max_results: int = DEFAULT_RESULTS,
    sort: str = "relevance",
    year_from: int | None = None,
    year_to: int | None = None,
    publication_type: str = DEFAULT_PUBLICATION_TYPE,
    language: str = DEFAULT_LANGUAGE,
) -> dict[str, Any]:
    """Search OpenAlex for academic papers using the configured journal collection."""
    try:
        normalized = _validate_arguments(
            query=query,
            max_results=max_results,
            sort=sort,
            year_from=year_from,
            year_to=year_to,
            publication_type=publication_type,
            language=language,
        )
    except InvalidSearchArguments as exc:
        return _error("invalid_arguments", str(exc))

    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if not api_key:
        return _error(
            "missing_api_key",
            "OPENALEX_API_KEY must be set in the MCP server environment.",
        )

    try:
        source_ids = effective_source_ids()
    except JournalConfigurationError as exc:
        return _error("invalid_journal_configuration", str(exc))

    params = {
        "search": normalized["query"],
        "sort": _sort_parameter(normalized["sort"]),
        "per-page": normalized["max_results"],
        "select": (
            "id,title,authorships,publication_year,cited_by_count,doi,"
            "primary_location,type,abstract_inverted_index"
        ),
        "filter": _filter_parameter(
            source_ids=source_ids,
            year_from=normalized["year_from"],
            year_to=normalized["year_to"],
            publication_type=normalized["publication_type"],
            language=normalized["language"],
        ),
        "api_key": api_key,
    }

    try:
        data = _request_openalex(params)
    except urllib.error.HTTPError as exc:
        return _error(
            "openalex_http_error",
            f"OpenAlex request failed with HTTP status {exc.code}.",
        )
    except (urllib.error.URLError, TimeoutError):
        return _error("openalex_unavailable", "OpenAlex could not be reached.")
    except ResponseTooLargeError:
        return _error("openalex_response_too_large", "OpenAlex response was too large.")
    except InvalidOpenAlexResponseError:
        return _error(
            "openalex_invalid_response",
            "OpenAlex returned an invalid response.",
        )

    works = data.get("results")
    if not isinstance(works, list):
        return _error("openalex_invalid_response", "OpenAlex returned an invalid response.")

    papers = [
        _paper_from_work(work, rank)
        for rank, work in enumerate(works[: normalized["max_results"]], start=1)
        if isinstance(work, dict)
    ]

    result: dict[str, Any] = {
        "query": normalized["query"],
        "source": "openalex",
        "count": len(papers),
        "results": papers,
    }
    if not papers:
        result["message"] = "No papers found."
    return result


def _validate_arguments(
    *,
    query: object,
    max_results: object,
    sort: object,
    year_from: object,
    year_to: object,
    publication_type: object,
    language: object,
) -> dict[str, Any]:
    if not isinstance(query, str):
        raise InvalidSearchArguments("query must be a string.")
    query = query.strip()
    if not query:
        raise InvalidSearchArguments("query must not be empty.")
    if len(query) > MAX_QUERY_CHARS:
        raise InvalidSearchArguments(f"query must be at most {MAX_QUERY_CHARS} characters.")

    if isinstance(max_results, bool) or not isinstance(max_results, int):
        raise InvalidSearchArguments("max_results must be an integer.")
    if not 1 <= max_results <= MAX_RESULTS:
        raise InvalidSearchArguments(
            f"max_results must be between 1 and {MAX_RESULTS}."
        )

    if not isinstance(sort, str) or sort not in VALID_SORTS:
        raise InvalidSearchArguments(
            f"sort must be one of: {', '.join(VALID_SORTS)}."
        )

    year_from = _validate_year(year_from, "year_from")
    year_to = _validate_year(year_to, "year_to")
    if year_from is not None and year_to is not None and year_from > year_to:
        raise InvalidSearchArguments("year_from must not be later than year_to.")

    if (
        not isinstance(publication_type, str)
        or publication_type not in VALID_PUBLICATION_TYPES
    ):
        raise InvalidSearchArguments(
            f"publication_type must be one of: {', '.join(VALID_PUBLICATION_TYPES)}."
        )

    if not isinstance(language, str) or not _LANGUAGE_PATTERN.fullmatch(language):
        raise InvalidSearchArguments(
            "language must be a lowercase ISO 639-1 or ISO 639-2 code."
        )

    return {
        "query": query,
        "max_results": max_results,
        "sort": sort,
        "year_from": year_from,
        "year_to": year_to,
        "publication_type": publication_type,
        "language": language,
    }


def _validate_year(value: object, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidSearchArguments(f"{field_name} must be an integer.")

    max_year = datetime.now(timezone.utc).year + 1
    if not _MIN_YEAR <= value <= max_year:
        raise InvalidSearchArguments(
            f"{field_name} must be between {_MIN_YEAR} and {max_year}."
        )
    return value


def _sort_parameter(sort: str) -> str:
    return {
        "relevance": "relevance_score:desc",
        "citations": "cited_by_count:desc",
        "date": "publication_date:desc",
    }[sort]


def _filter_parameter(
    *,
    source_ids: tuple[str, ...],
    year_from: int | None,
    year_to: int | None,
    publication_type: str,
    language: str,
) -> str:
    filters = [
        f"primary_location.source.id:{'|'.join(source_ids)}",
        f"primary_location.source.type:{publication_type}",
        f"language:{language}",
    ]

    if year_from is not None and year_to is not None:
        filters.append(f"publication_year:{year_from}-{year_to}")
    elif year_from is not None:
        filters.append(f"publication_year:{year_from}-")
    elif year_to is not None:
        filters.append(f"publication_year:-{year_to}")

    return ",".join(filters)


def _request_openalex(params: dict[str, Any]) -> dict[str, Any]:
    url = f"{OPENALEX_WORKS_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "folium-paper-mcp/0.1",
        },
    )

    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        body = response.read(MAX_RESPONSE_BYTES + 1)

    if len(body) > MAX_RESPONSE_BYTES:
        raise ResponseTooLargeError

    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidOpenAlexResponseError from exc
    if not isinstance(data, dict):
        raise InvalidOpenAlexResponseError
    return data


def _paper_from_work(work: dict[str, Any], rank: int) -> dict[str, Any]:
    primary_location = work.get("primary_location")
    primary_location = primary_location if isinstance(primary_location, dict) else {}
    source = primary_location.get("source")
    source = source if isinstance(source, dict) else {}

    openalex_id = _safe_text(work.get("id"), _MAX_IDENTIFIER_CHARS)
    doi = _safe_text(work.get("doi"), _MAX_IDENTIFIER_CHARS)
    return {
        "rank": rank,
        "title": _safe_text(work.get("title"), _MAX_TITLE_CHARS) or "Untitled",
        "authors": _author_names(work.get("authorships")),
        "year": work.get("publication_year")
        if isinstance(work.get("publication_year"), int)
        else None,
        "citations": work.get("cited_by_count")
        if isinstance(work.get("cited_by_count"), int)
        else 0,
        "type": _format_type(work.get("type")),
        "venue": _safe_text(source.get("display_name"), _MAX_VENUE_CHARS),
        "doi": doi,
        "abstract": _format_abstract(work.get("abstract_inverted_index")),
        "source": "openalex",
        "openalex_id": openalex_id,
        "evidence_url": openalex_id or doi,
        "verification_status": "confirmed",
    }


def _author_names(authorships: object) -> list[str]:
    if not isinstance(authorships, list):
        return []

    names = []
    for authorship in authorships[:_MAX_AUTHORS]:
        if not isinstance(authorship, dict):
            continue
        author = authorship.get("author")
        author = author if isinstance(author, dict) else {}
        name = _safe_text(author.get("display_name"), _MAX_AUTHOR_NAME_CHARS)
        names.append(name or "Unknown")
    return names


def _format_type(value: object) -> str:
    type_map = {
        "journal-article": "Journal",
        "proceedings-article": "Conference",
        "book-chapter": "Book Chapter",
        "book": "Book",
        "dataset": "Dataset",
        "preprint": "Preprint",
    }
    return type_map.get(value, "Unknown") if isinstance(value, str) else "Unknown"


def _format_abstract(abstract_index: object) -> str:
    if not isinstance(abstract_index, dict) or not abstract_index:
        return ""

    positions = [
        position
        for values in abstract_index.values()
        if isinstance(values, list)
        for position in values
        if isinstance(position, int) and 0 <= position < MAX_ABSTRACT_WORDS
    ]
    if not positions:
        return ""

    words = [""] * (max(positions) + 1)
    for word, values in abstract_index.items():
        if not isinstance(values, list):
            continue
        for position in values:
            if isinstance(position, int) and 0 <= position < len(words):
                words[position] = str(word)

    return _safe_text(" ".join(word for word in words if word), MAX_ABSTRACT_CHARS)


def _safe_text(value: object, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    text = re.sub(r"<[^>]+>", "", value).strip()
    return text[:limit].rstrip()


def _error(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


class ResponseTooLargeError(ValueError):
    """Raised when the upstream response exceeds the fixed size limit."""


class InvalidOpenAlexResponseError(ValueError):
    """Raised when the upstream response cannot be used safely."""
