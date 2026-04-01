"""Base types and helpers for country registry adapters."""

from __future__ import annotations

import asyncio
import gzip
import zipfile
from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import httpx
import polars as pl

from company_resolver.config import (
    AppPaths,
    get_http_retries,
    get_http_timeout_seconds,
    get_max_download_concurrency,
)
from company_resolver.exceptions import NetworkDownloadError
from company_resolver.models import NormalizedCompanyRow


@dataclass(slots=True, frozen=True)
class DownloadTarget:
    """A single remote file required by an adapter."""

    url: str
    filename: str


def data_type_map(columns: Sequence[str]) -> dict[str, pl.DataType]:
    """Return a string schema override for the requested columns."""
    return {column: pl.Utf8() for column in columns}


def iter_csv_batches(
    path: Path,
    *,
    columns: Sequence[str],
    separator: str = ",",
    has_header: bool = True,
    batch_size: int = 50_000,
) -> Iterator[pl.DataFrame]:
    """Yield CSV batches using Polars' batched reader."""
    reader = pl.read_csv_batched(
        path,
        columns=list(columns),
        separator=separator,
        has_header=has_header,
        schema_overrides=data_type_map(columns),
        infer_schema_length=0,
        batch_size=batch_size,
        low_memory=True,
    )
    while True:
        batches = reader.next_batches(1)
        if not batches:
            break
        yield from batches


def frame_to_rows(frame: pl.DataFrame) -> list[NormalizedCompanyRow]:
    """Convert a standardized Polars frame to normalized company rows."""
    if frame.is_empty():
        return []
    return [
        NormalizedCompanyRow(
            source_id=str(record["source_id"]),
            name=str(record["name"]),
            original_code=(
                str(record["original_code"]) if record["original_code"] is not None else None
            ),
        )
        for record in frame.iter_rows(named=True)
    ]


class CountryAdapter(ABC):
    """Abstract adapter for a country's registry source."""

    country_code: str
    code_system: str

    def __init__(self, paths: AppPaths) -> None:
        self.paths = paths

    @abstractmethod
    def build_manifest(self) -> Sequence[DownloadTarget]:
        """Return the remote files required for ingestion."""

    async def download(self, client: httpx.AsyncClient, download_dir: Path) -> list[Path]:
        """Download all required source files into the download directory."""
        download_dir.mkdir(parents=True, exist_ok=True)
        semaphore = asyncio.Semaphore(get_max_download_concurrency())
        manifest = self.build_manifest()
        tasks = [
            asyncio.create_task(
                self._download_target(
                    target=target,
                    destination=download_dir / target.filename,
                    client=client,
                    semaphore=semaphore,
                )
            )
            for target in manifest
        ]
        return list(await asyncio.gather(*tasks))

    @abstractmethod
    def normalize_batches(
        self, extracted_paths: Sequence[Path]
    ) -> Iterator[list[NormalizedCompanyRow]]:
        """Parse extracted artifacts and yield normalized company rows in batches."""

    async def enrich_batch(
        self,
        batch: list[NormalizedCompanyRow],
        client: httpx.AsyncClient,
    ) -> list[NormalizedCompanyRow]:
        """Optionally enrich a normalized batch before mapping."""
        return batch

    def extract(self, downloaded_paths: Sequence[Path], staging_dir: Path) -> list[Path]:
        """Extract archives and return the extracted paths."""
        staging_dir.mkdir(parents=True, exist_ok=True)
        extracted: list[Path] = []
        for downloaded_path in downloaded_paths:
            if zipfile.is_zipfile(downloaded_path):
                target_dir = staging_dir / downloaded_path.stem
                target_dir.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(downloaded_path) as archive:
                    archive.extractall(target_dir)
                extracted.extend(sorted(path for path in target_dir.rglob("*") if path.is_file()))
                continue
            if downloaded_path.suffix == ".gz":
                destination = staging_dir / downloaded_path.with_suffix("").name
                with gzip.open(downloaded_path, "rb") as source, destination.open("wb") as target:
                    target.write(source.read())
                extracted.append(destination)
                continue
            extracted.append(downloaded_path)
        return extracted

    async def _download_target(
        self,
        *,
        target: DownloadTarget,
        destination: Path,
        client: httpx.AsyncClient,
        semaphore: asyncio.Semaphore,
    ) -> Path:
        retries = get_http_retries()
        timeout_seconds = get_http_timeout_seconds()
        async with semaphore:
            for attempt in range(1, retries + 1):
                try:
                    async with client.stream(
                        "GET",
                        target.url,
                        follow_redirects=True,
                        timeout=httpx.Timeout(timeout_seconds, connect=timeout_seconds),
                    ) as response:
                        response.raise_for_status()
                        with destination.open("wb") as handle:
                            async for chunk in response.aiter_bytes():
                                handle.write(chunk)
                    return destination
                except (httpx.HTTPError, OSError) as exc:
                    if attempt >= retries:
                        raise NetworkDownloadError(
                            f"Failed to download {target.url} after {retries} attempts."
                        ) from exc
                    await asyncio.sleep(float(attempt))
        raise NetworkDownloadError(f"Failed to download {target.url}.")
