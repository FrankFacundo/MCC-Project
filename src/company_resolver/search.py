"""Search query construction and service helpers."""

from __future__ import annotations

import re

from company_resolver.db import Database, normalize_search_text
from company_resolver.models import SearchResponse


def build_fts_query(query: str) -> str:
    """Build an FTS5 prefix query from a free-form company string."""
    normalized = normalize_search_text(query)
    tokens = [token for token in re.split(r"\s+", normalized) if token]
    return " ".join(f"{token}*" for token in tokens)


def search_companies(
    database: Database,
    query: str,
    country: str | None = None,
    limit: int = 10,
) -> SearchResponse:
    """Search the local SQLite index and return a typed response."""
    fts_query = build_fts_query(query)
    if not fts_query:
        return SearchResponse(query=query, country=country, match_count=0, matches=[])
    matches = database.search(fts_query=fts_query, query=query, country=country, limit=limit)
    return SearchResponse(
        query=query,
        country=country,
        match_count=len(matches),
        matches=matches,
    )
