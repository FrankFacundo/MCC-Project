"""Luxembourg adapter."""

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


class LuxembourgAdapter(CountryAdapter):
    """Ingest a configurable public Luxembourg company-level dataset."""

    country_code = "LU"
    code_system = "NACE"

    def build_manifest(self) -> Sequence[DownloadTarget]:
        url = os.getenv("COMPANY_RESOLVER_LU_SOURCE_URL")
        if not url:
            raise ConfigurationError("COMPANY_RESOLVER_LU_SOURCE_URL must be set for LU updates.")
        filename = Path(url).name or "lu-source.csv"
        return [DownloadTarget(url=url, filename=filename)]

    def normalize_batches(
        self, extracted_paths: Sequence[Path]
    ) -> Iterator[list[NormalizedCompanyRow]]:
        source_path = extracted_paths[0]
        if source_path.suffix.lower() == ".parquet":
            lazy_frame = pl.scan_parquet(source_path)
            columns = self._resolve_columns(lazy_frame.collect_schema().names())
            frame = (
                lazy_frame.select(
                    pl.col(columns["id"]).alias("source_id"),
                    pl.col(columns["name"]).alias("name"),
                    pl.col(columns["nace"]).alias("original_code"),
                )
                .collect(engine="streaming")
                .filter(
                    pl.col("source_id").is_not_null()
                    & pl.col("name").is_not_null()
                    & pl.col("original_code").is_not_null()
                )
            )
            for slice_frame in frame.iter_slices(n_rows=50_000):
                rows = frame_to_rows(slice_frame)
                if rows:
                    yield rows
            return
        header = pl.read_csv(source_path, n_rows=0)
        columns = self._resolve_columns(header.columns)
        for batch in iter_csv_batches(source_path, columns=list(columns.values())):
            normalized = batch.select(
                pl.col(columns["id"]).alias("source_id"),
                pl.col(columns["name"]).alias("name"),
                pl.col(columns["nace"]).alias("original_code"),
            ).filter(
                pl.col("source_id").is_not_null()
                & pl.col("name").is_not_null()
                & pl.col("original_code").is_not_null()
            )
            rows = frame_to_rows(normalized)
            if rows:
                yield rows

    def _resolve_columns(self, columns: Sequence[str]) -> dict[str, str]:
        aliases = {
            "id": ("id", "company_id", "registration_number", "matricule", "identifier"),
            "name": ("name", "company_name", "denomination", "raison_sociale", "legal_name"),
            "nace": ("nace", "nace_code", "nace_rev2", "activity_code"),
        }
        resolved: dict[str, str] = {}
        for logical_name, candidates in aliases.items():
            match = next((column for column in columns if column in candidates), None)
            if match is None:
                joined = ", ".join(columns)
                raise SourceContractError(
                    f"Luxembourg source must expose company-level id, name, and nace columns. "
                    f"Available columns: {joined}."
                )
            resolved[logical_name] = match
        return resolved
