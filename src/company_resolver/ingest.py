"""Async ingestion orchestration."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import httpx

from company_resolver.config import AppPaths, get_http_timeout_seconds
from company_resolver.db import Database
from company_resolver.exceptions import TaxonomyMappingError
from company_resolver.mapper import TaxonomyMapper
from company_resolver.models import PersistedCompanyRow, UpdateResult
from company_resolver.sources import get_adapter


class IngestionService:
    """Download, normalize, map, and persist country registry data."""

    def __init__(self, paths: AppPaths, database: Database, mapper: TaxonomyMapper) -> None:
        self._paths = paths
        self._database = database
        self._mapper = mapper

    async def update_country(self, country: str) -> UpdateResult:
        """Run a full refresh for one country."""
        normalized_country = country.upper()
        adapter = get_adapter(normalized_country, self._paths)
        self._paths.ensure()
        self._database.initialize()
        download_dir = self._paths.downloads_dir / normalized_country
        staging_dir = self._paths.staging_dir / normalized_country
        if download_dir.exists():
            shutil.rmtree(download_dir)
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
        download_dir.mkdir(parents=True, exist_ok=True)
        staging_dir.mkdir(parents=True, exist_ok=True)
        started_at = time.perf_counter()
        timeout = get_http_timeout_seconds()
        rows_skipped = 0
        downloaded_paths: list[Path] = []

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout, connect=timeout),
            headers={"User-Agent": "company-resolver/0.1.0"},
        ) as client:
            downloaded_paths = await adapter.download(client, download_dir)
            extracted_paths = adapter.extract(downloaded_paths, staging_dir)

            persisted_row_batches: list[list[PersistedCompanyRow]] = []
            for batch in adapter.normalize_batches(extracted_paths):
                enriched_batch = await adapter.enrich_batch(batch, client)
                persisted_batch: list[PersistedCompanyRow] = []
                for row in enriched_batch:
                    if not row.original_code:
                        rows_skipped += 1
                        continue
                    try:
                        mapping = self._mapper.resolve_to_mcc(
                            adapter.code_system, row.original_code
                        )
                    except TaxonomyMappingError:
                        rows_skipped += 1
                        continue
                    persisted_batch.append(
                        PersistedCompanyRow(
                            country=normalized_country,
                            source_id=row.source_id,
                            name=row.name,
                            original_code=mapping.source_code,
                            mcc_code=mapping.mcc_code,
                        )
                    )
                if persisted_batch:
                    persisted_row_batches.append(persisted_batch)

        duration_seconds = time.perf_counter() - started_at
        rows_loaded = self._database.replace_country_rows(
            country=normalized_country,
            row_batches=persisted_row_batches,
            rows_skipped=rows_skipped,
            downloaded_files=[str(path) for path in downloaded_paths],
            duration_seconds=duration_seconds,
        )
        return UpdateResult(
            country=normalized_country,
            rows_loaded=rows_loaded,
            rows_skipped=rows_skipped,
            downloaded_files=[str(path) for path in downloaded_paths],
            duration_seconds=round(duration_seconds, 3),
        )
