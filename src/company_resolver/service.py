"""Public service layer for CLI and Python callers."""

from __future__ import annotations

import asyncio

from company_resolver.config import get_paths
from company_resolver.db import Database
from company_resolver.ingest import IngestionService
from company_resolver.mapper import TaxonomyMapper
from company_resolver.models import SearchResponse, UpdateResult
from company_resolver.search import search_companies as run_search


class CompanyResolverService:
    """Facade over ingestion and search workflows."""

    def __init__(self) -> None:
        self._paths = get_paths()
        self._paths.ensure()
        self._database = Database(self._paths.db_path)
        self._database.initialize()
        self._mapper = TaxonomyMapper()
        self._ingestion = IngestionService(self._paths, self._database, self._mapper)

    async def update_country(self, country: str) -> UpdateResult:
        """Run a full country refresh."""
        return await self._ingestion.update_country(country)

    def search_companies(
        self, query: str, country: str | None = None, limit: int = 10
    ) -> SearchResponse:
        """Search the local database for company matches."""
        return run_search(
            self._database, query=query, country=(country.upper() if country else None), limit=limit
        )


def update_country(country: str) -> UpdateResult:
    """Public synchronous helper for country refreshes."""
    return asyncio.run(CompanyResolverService().update_country(country.upper()))


def search_companies(query: str, country: str | None = None, limit: int = 10) -> SearchResponse:
    """Public synchronous helper for company search."""
    normalized_country = country.upper() if country else None
    return CompanyResolverService().search_companies(
        query=query, country=normalized_country, limit=limit
    )
