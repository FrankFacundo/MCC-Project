"""Japan Corporate Number adapter with official enrichment."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import httpx
import polars as pl

from company_resolver.exceptions import ConfigurationError, NetworkDownloadError
from company_resolver.models import NormalizedCompanyRow
from company_resolver.sources.base import (
    CountryAdapter,
    DownloadTarget,
    frame_to_rows,
    iter_csv_batches,
)


class JapanAdapter(CountryAdapter):
    """Ingest NTA corporate numbers and enrich them with JSIC codes."""

    country_code = "JP"
    code_system = "JSIC"

    def build_manifest(self) -> Sequence[DownloadTarget]:
        url = os.getenv("COMPANY_RESOLVER_JP_SOURCE_URL")
        if not url:
            raise ConfigurationError("COMPANY_RESOLVER_JP_SOURCE_URL must be set for JP updates.")
        return [DownloadTarget(url=url, filename=Path(url).name or "jp-source.csv")]

    def normalize_batches(
        self, extracted_paths: Sequence[Path]
    ) -> Iterator[list[NormalizedCompanyRow]]:
        csv_path = next((path for path in extracted_paths if path.suffix.lower() == ".csv"), None)
        if csv_path is None:
            raise ConfigurationError("Japan source archive did not contain a CSV file.")
        header = pl.read_csv(csv_path, n_rows=0)
        if {"corporate_number", "name"}.issubset(set(header.columns)):
            columns = ["corporate_number", "name"]
            if "jsic_code" in header.columns:
                columns.append("jsic_code")
            for batch in iter_csv_batches(csv_path, columns=columns):
                original_code_expr = (
                    pl.col("jsic_code") if "jsic_code" in batch.columns else pl.lit(None)
                )
                normalized = batch.select(
                    pl.col("corporate_number").alias("source_id"),
                    pl.col("name"),
                    original_code_expr.alias("original_code"),
                )
                rows = frame_to_rows(
                    normalized.filter(
                        pl.col("source_id").is_not_null() & pl.col("name").is_not_null()
                    )
                )
                if rows:
                    yield rows
            return
        raise ConfigurationError(
            "Japan source must expose at least corporate_number and name columns."
        )

    async def enrich_batch(
        self,
        batch: list[NormalizedCompanyRow],
        client: httpx.AsyncClient,
    ) -> list[NormalizedCompanyRow]:
        token = os.getenv("GBIZINFO_API_TOKEN")
        if not token:
            raise ConfigurationError("GBIZINFO_API_TOKEN must be set for JP updates.")
        base_url = os.getenv(
            "COMPANY_RESOLVER_JP_ENRICHMENT_URL", "https://info.gbiz.go.jp/hojin/v1/hojin"
        )
        semaphore = asyncio.Semaphore(10)
        tasks = [
            asyncio.create_task(self._enrich_row(row, client, semaphore, token, base_url))
            for row in batch
        ]
        return list(await asyncio.gather(*tasks))

    async def _enrich_row(
        self,
        row: NormalizedCompanyRow,
        client: httpx.AsyncClient,
        semaphore: asyncio.Semaphore,
        token: str,
        base_url: str,
    ) -> NormalizedCompanyRow:
        if row.original_code:
            return row
        headers = {"Accept": "application/json", "X-API-KEY": token}
        async with semaphore:
            try:
                response = await client.get(
                    f"{base_url.rstrip('/')}/{row.source_id}", headers=headers
                )
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise NetworkDownloadError(
                    f"Failed to enrich Japan corporate number {row.source_id}."
                ) from exc
        payload = response.json()
        jsic_code = self._extract_jsic_code(payload)
        return NormalizedCompanyRow(source_id=row.source_id, name=row.name, original_code=jsic_code)

    def _extract_jsic_code(self, payload: dict[str, Any]) -> str:
        candidates = (
            "industryCode",
            "industry_code",
            "jsicCode",
            "jsic_code",
            "majorClassificationCode",
            "major_classification_code",
        )
        queue: list[Any] = [payload]
        while queue:
            current = queue.pop(0)
            if isinstance(current, dict):
                for key, value in current.items():
                    if key in candidates and value not in (None, ""):
                        return str(value)
                    queue.append(value)
            elif isinstance(current, list):
                queue.extend(current)
        raise ConfigurationError("Japan enrichment response did not contain a JSIC code.")
