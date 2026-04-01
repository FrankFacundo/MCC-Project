"""France Sirene adapter."""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from pathlib import Path

import polars as pl

from company_resolver.exceptions import SourceContractError
from company_resolver.models import NormalizedCompanyRow
from company_resolver.sources.base import (
    CountryAdapter,
    DownloadTarget,
    frame_to_rows,
    iter_csv_batches,
)


class FranceAdapter(CountryAdapter):
    """Ingest France Base Sirene legal-unit records."""

    country_code = "FR"
    code_system = "NAF"
    default_url = "https://files.data.gouv.fr/insee-sirene/StockUniteLegale_utf8.zip"

    def build_manifest(self) -> Sequence[DownloadTarget]:
        url = os.getenv("COMPANY_RESOLVER_FR_SOURCE_URL", self.default_url)
        return [DownloadTarget(url=url, filename="fr-stock-unite-legale.zip")]

    def normalize_batches(
        self, extracted_paths: Sequence[Path]
    ) -> Iterator[list[NormalizedCompanyRow]]:
        csv_path = next((path for path in extracted_paths if path.suffix.lower() == ".csv"), None)
        if csv_path is None:
            raise SourceContractError("France source archive did not contain a CSV file.")
        columns = [
            "siren",
            "statutDiffusionUniteLegale",
            "denominationUniteLegale",
            "denominationUsuelle1UniteLegale",
            "denominationUsuelle2UniteLegale",
            "denominationUsuelle3UniteLegale",
            "nomUniteLegale",
            "nomUsageUniteLegale",
            "prenom1UniteLegale",
            "prenomUsuelUniteLegale",
            "activitePrincipaleUniteLegale",
        ]
        for batch in iter_csv_batches(csv_path, columns=columns):
            organization_name = pl.coalesce(
                [
                    pl.col("denominationUniteLegale"),
                    pl.col("denominationUsuelle1UniteLegale"),
                    pl.col("denominationUsuelle2UniteLegale"),
                    pl.col("denominationUsuelle3UniteLegale"),
                ]
            )
            personal_name = pl.concat_str(
                [
                    pl.col("nomUsageUniteLegale"),
                    pl.col("nomUniteLegale"),
                    pl.col("prenomUsuelUniteLegale"),
                    pl.col("prenom1UniteLegale"),
                ],
                separator=" ",
                ignore_nulls=True,
            ).str.strip_chars()
            normalized = (
                batch.filter(pl.col("statutDiffusionUniteLegale") != "P")
                .with_columns(
                    name=pl.when(organization_name.is_not_null())
                    .then(organization_name)
                    .otherwise(personal_name),
                )
                .select(
                    pl.col("siren").alias("source_id"),
                    pl.col("name"),
                    pl.col("activitePrincipaleUniteLegale").alias("original_code"),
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
