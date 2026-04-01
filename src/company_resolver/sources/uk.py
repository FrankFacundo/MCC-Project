"""United Kingdom Companies House adapter."""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from pathlib import Path

import polars as pl

from company_resolver.exceptions import ConfigurationError, SourceContractError
from company_resolver.models import NormalizedCompanyRow
from company_resolver.sources.base import (
    CountryAdapter,
    DownloadTarget,
    frame_to_rows,
    iter_csv_batches,
)


class UnitedKingdomAdapter(CountryAdapter):
    """Ingest Companies House Basic Company Data."""

    country_code = "UK"
    code_system = "SIC"

    def build_manifest(self) -> Sequence[DownloadTarget]:
        url = os.getenv("COMPANY_RESOLVER_UK_SOURCE_URL")
        if not url:
            raise ConfigurationError("COMPANY_RESOLVER_UK_SOURCE_URL must be set for UK updates.")
        return [DownloadTarget(url=url, filename="uk-basic-company-data.zip")]

    def normalize_batches(
        self, extracted_paths: Sequence[Path]
    ) -> Iterator[list[NormalizedCompanyRow]]:
        csv_path = next((path for path in extracted_paths if path.suffix.lower() == ".csv"), None)
        if csv_path is None:
            raise SourceContractError("UK source archive did not contain a CSV file.")
        columns = [
            "CompanyNumber",
            "CompanyName",
            "SICCode.SicText_1",
            "SICCode.SicText_2",
            "SICCode.SicText_3",
            "SICCode.SicText_4",
        ]
        for batch in iter_csv_batches(csv_path, columns=columns):
            first_code = pl.coalesce(
                [
                    pl.col("SICCode.SicText_1"),
                    pl.col("SICCode.SicText_2"),
                    pl.col("SICCode.SicText_3"),
                    pl.col("SICCode.SicText_4"),
                ]
            )
            normalized = (
                batch.with_columns(
                    original_code=first_code.str.extract(r"([0-9A-Za-z]+)", 1),
                )
                .select(
                    pl.col("CompanyNumber").alias("source_id"),
                    pl.col("CompanyName").alias("name"),
                    pl.col("original_code"),
                )
                .filter(
                    pl.col("source_id").is_not_null()
                    & pl.col("name").is_not_null()
                    & pl.col("original_code").is_not_null()
                )
            )
            rows = frame_to_rows(normalized)
            if rows:
                yield rows
