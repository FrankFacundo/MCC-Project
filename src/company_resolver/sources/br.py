"""Brazil Receita Federal adapter."""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from pathlib import Path

import polars as pl

from company_resolver.exceptions import ConfigurationError, SourceContractError
from company_resolver.models import NormalizedCompanyRow
from company_resolver.sources.base import CountryAdapter, DownloadTarget, frame_to_rows


class BrazilAdapter(CountryAdapter):
    """Join Receita Federal Empresas and Estabelecimentos to create one company row."""

    country_code = "BR"
    code_system = "CNAE"

    def build_manifest(self) -> Sequence[DownloadTarget]:
        empresas_url = os.getenv("COMPANY_RESOLVER_BR_EMPRESAS_URL")
        estabelecimentos_url = os.getenv("COMPANY_RESOLVER_BR_ESTABELECIMENTOS_URL")
        if not empresas_url or not estabelecimentos_url:
            raise ConfigurationError(
                "COMPANY_RESOLVER_BR_EMPRESAS_URL and "
                "COMPANY_RESOLVER_BR_ESTABELECIMENTOS_URL must be set."
            )
        return [
            DownloadTarget(url=empresas_url, filename=Path(empresas_url).name or "empresas.csv"),
            DownloadTarget(
                url=estabelecimentos_url,
                filename=Path(estabelecimentos_url).name or "estabelecimentos.csv",
            ),
        ]

    def normalize_batches(
        self, extracted_paths: Sequence[Path]
    ) -> Iterator[list[NormalizedCompanyRow]]:
        empresas_path = next(
            (path for path in extracted_paths if "empresa" in path.stem.lower()), None
        )
        estabelecimentos_path = next(
            (path for path in extracted_paths if "estabelecimento" in path.stem.lower()),
            None,
        )
        if empresas_path is None or estabelecimentos_path is None:
            raise SourceContractError(
                "Brazil source files must include both Empresas and Estabelecimentos extracts."
            )
        empresas = self._load_empresas(empresas_path)
        estabelecimentos = self._load_estabelecimentos(estabelecimentos_path)
        joined = (
            estabelecimentos.join(empresas, on="cnpj_basico", how="inner")
            .select(
                pl.concat_str(
                    [pl.col("cnpj_basico"), pl.col("cnpj_ordem"), pl.col("cnpj_dv")],
                    separator="",
                ).alias("source_id"),
                pl.col("razao_social").alias("name"),
                pl.col("cnae_principal").alias("original_code"),
            )
            .filter(
                pl.col("source_id").is_not_null()
                & pl.col("name").is_not_null()
                & pl.col("original_code").is_not_null()
            )
        )
        for slice_frame in joined.iter_slices(n_rows=50_000):
            rows = frame_to_rows(slice_frame)
            if rows:
                yield rows

    def _load_empresas(self, path: Path) -> pl.DataFrame:
        frame = self._read_header_or_fallback(
            path=path,
            required_columns={"cnpj_basico", "razao_social"},
            header_projection=["cnpj_basico", "razao_social"],
            headerless_projection={
                "column_1": "cnpj_basico",
                "column_2": "razao_social",
            },
        )
        return frame.select("cnpj_basico", "razao_social")

    def _load_estabelecimentos(self, path: Path) -> pl.DataFrame:
        frame = self._read_header_or_fallback(
            path=path,
            required_columns={
                "cnpj_basico",
                "cnpj_ordem",
                "cnpj_dv",
                "identificador_matriz_filial",
                "cnae_principal",
            },
            header_projection=[
                "cnpj_basico",
                "cnpj_ordem",
                "cnpj_dv",
                "identificador_matriz_filial",
                "cnae_principal",
            ],
            headerless_projection={
                "column_1": "cnpj_basico",
                "column_2": "cnpj_ordem",
                "column_3": "cnpj_dv",
                "column_4": "identificador_matriz_filial",
                "column_12": "cnae_principal",
            },
        )
        return frame.filter(pl.col("identificador_matriz_filial") == "1").select(
            "cnpj_basico",
            "cnpj_ordem",
            "cnpj_dv",
            "cnae_principal",
        )

    def _read_header_or_fallback(
        self,
        *,
        path: Path,
        required_columns: set[str],
        header_projection: list[str],
        headerless_projection: dict[str, str],
    ) -> pl.DataFrame:
        header = pl.read_csv(path, separator=";", n_rows=0, infer_schema_length=0)
        if required_columns.issubset(set(header.columns)):
            return pl.read_csv(
                path,
                separator=";",
                columns=header_projection,
                schema_overrides={column: pl.String for column in header_projection},
                infer_schema_length=0,
            )
        frame = pl.read_csv(
            path,
            separator=";",
            has_header=False,
            infer_schema_length=0,
            truncate_ragged_lines=True,
        )
        generated_columns = [f"column_{index}" for index in range(1, frame.width + 1)]
        frame.columns = generated_columns
        if not set(headerless_projection).issubset(set(frame.columns)):
            raise SourceContractError(f"Unexpected Brazil source layout for {path}.")
        return frame.rename(headerless_projection)
