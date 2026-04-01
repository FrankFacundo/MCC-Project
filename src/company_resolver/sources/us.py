"""United States SEC adapter."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import polars as pl

from company_resolver.exceptions import SourceContractError
from company_resolver.models import NormalizedCompanyRow
from company_resolver.sources.base import CountryAdapter, DownloadTarget, frame_to_rows


class UnitedStatesAdapter(CountryAdapter):
    """Ingest SEC company submissions and extract SIC codes."""

    country_code = "US"
    code_system = "SIC"
    default_url = "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip"

    def build_manifest(self) -> Sequence[DownloadTarget]:
        url = os.getenv("COMPANY_RESOLVER_US_SOURCE_URL", self.default_url)
        return [DownloadTarget(url=url, filename="us-sec-submissions.zip")]

    def normalize_batches(
        self, extracted_paths: Sequence[Path]
    ) -> Iterator[list[NormalizedCompanyRow]]:
        batch_records: list[dict[str, str]] = []
        json_paths = [path for path in extracted_paths if path.suffix.lower() == ".json"]
        if not json_paths:
            raise SourceContractError("US source archive did not contain JSON submissions.")
        for json_path in json_paths:
            for record in self._iter_submission_records(json_path):
                batch_records.append(record)
                if len(batch_records) >= 1000:
                    frame = pl.DataFrame(batch_records)
                    yield frame_to_rows(frame.select("source_id", "name", "original_code"))
                    batch_records = []
        if batch_records:
            frame = pl.DataFrame(batch_records)
            yield frame_to_rows(frame.select("source_id", "name", "original_code"))

    def _iter_submission_records(self, path: Path) -> Iterator[dict[str, str]]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            items = payload
        elif (
            isinstance(payload, dict)
            and "companies" in payload
            and isinstance(payload["companies"], list)
        ):
            items = payload["companies"]
        else:
            items = [payload]
        for item in items:
            source_id = self._extract_value(item, ("cik", "cikNumber", "source_id"))
            name = self._extract_value(item, ("name", "companyName"))
            original_code = self._extract_value(item, ("sic", "sicCode"))
            if source_id and name and original_code:
                yield {
                    "source_id": str(source_id).zfill(10),
                    "name": str(name),
                    "original_code": str(original_code),
                }

    def _extract_value(self, payload: dict[str, Any], keys: tuple[str, ...]) -> str | None:
        for key in keys:
            value = payload.get(key)
            if value not in (None, ""):
                return str(value)
        return None
