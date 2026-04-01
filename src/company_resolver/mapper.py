"""Taxonomy standardization from local industry codes to MCC."""

from __future__ import annotations

import csv
import re
from collections.abc import Sequence
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from company_resolver.exceptions import TaxonomyMappingError

REQUIRED_LOCAL_COLUMNS = {"source_code", "source_label", "isic_code", "isic_label"}
REQUIRED_MCC_COLUMNS = {"isic_code", "isic_label", "mcc_code", "mcc_label"}

LOCAL_CROSSWALKS = {
    "CNAE": "cnae_to_isic.csv",
    "JSIC": "jsic_to_isic.csv",
    "NAF": "naf_to_isic.csv",
    "NACE": "nace_to_isic.csv",
    "SIC": "sic_to_isic.csv",
}


@dataclass(slots=True, frozen=True)
class CodeMapping:
    """Resolved code mapping."""

    source_system: str
    source_code: str
    isic_code: str
    mcc_code: str


def normalize_code(source_system: str, code: str) -> str:
    """Normalize an upstream code to a compact lookup key."""
    cleaned = re.sub(r"[^0-9A-Za-z]+", "", code or "").upper()
    if not cleaned:
        raise TaxonomyMappingError(f"Empty code received for source system {source_system}.")
    return cleaned


def _validate_columns(
    path: Path,
    required_columns: set[str],
    fieldnames: Sequence[str] | None,
) -> None:
    if fieldnames is None:
        raise TaxonomyMappingError(f"Crosswalk {path} has no header row.")
    missing = sorted(required_columns.difference(fieldnames))
    if missing:
        raise TaxonomyMappingError(
            f"Crosswalk {path} is missing required columns: {', '.join(missing)}."
        )


def load_local_to_isic_crosswalk(path: Path, source_system: str) -> dict[str, tuple[str, str]]:
    """Load a local-code-to-ISIC crosswalk from CSV."""
    mapping: dict[str, tuple[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        _validate_columns(path, REQUIRED_LOCAL_COLUMNS, reader.fieldnames)
        for row in reader:
            normalized_key = normalize_code(source_system, row["source_code"])
            value = (row["isic_code"].strip(), row["isic_label"].strip())
            if normalized_key in mapping and mapping[normalized_key] != value:
                raise TaxonomyMappingError(
                    f"Duplicate conflicting mapping for {source_system}:{normalized_key} in {path}."
                )
            mapping[normalized_key] = value
    return mapping


def load_isic_to_mcc_crosswalk(path: Path) -> dict[str, tuple[str, str]]:
    """Load an ISIC-to-MCC crosswalk from CSV."""
    mapping: dict[str, tuple[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        _validate_columns(path, REQUIRED_MCC_COLUMNS, reader.fieldnames)
        for row in reader:
            isic_code = normalize_code("ISIC", row["isic_code"])
            value = (row["mcc_code"].strip(), row["mcc_label"].strip())
            if isic_code in mapping and mapping[isic_code] != value:
                raise TaxonomyMappingError(
                    f"Duplicate conflicting MCC mapping for ISIC:{isic_code} in {path}."
                )
            mapping[isic_code] = value
    return mapping


class TaxonomyMapper:
    """Resolve local registry codes to MCC codes through ISIC Rev.4."""

    def __init__(self, crosswalk_dir: Path | None = None) -> None:
        default_dir = files("company_resolver.data").joinpath("crosswalks")
        self._crosswalk_dir = Path(str(crosswalk_dir)) if crosswalk_dir else Path(str(default_dir))
        self._local_crosswalk_cache: dict[str, dict[str, tuple[str, str]]] = {}
        self._isic_to_mcc_cache: dict[str, tuple[str, str]] | None = None

    @property
    def crosswalk_dir(self) -> Path:
        """Return the configured crosswalk directory."""
        return self._crosswalk_dir

    def resolve_to_mcc(self, source_system: str, code: str) -> CodeMapping:
        """Resolve a local industry code to an MCC code."""
        normalized_system = source_system.upper()
        normalized_code = normalize_code(normalized_system, code)
        local_crosswalk = self._load_local_crosswalk(normalized_system)
        try:
            isic_code, _ = local_crosswalk[normalized_code]
        except KeyError as exc:
            raise TaxonomyMappingError(
                f"No ISIC crosswalk mapping found for {normalized_system}:{normalized_code}."
            ) from exc
        isic_to_mcc = self._load_isic_to_mcc()
        normalized_isic = normalize_code("ISIC", isic_code)
        try:
            mcc_code, _ = isic_to_mcc[normalized_isic]
        except KeyError as exc:
            raise TaxonomyMappingError(f"No MCC mapping found for ISIC:{normalized_isic}.") from exc
        return CodeMapping(
            source_system=normalized_system,
            source_code=normalized_code,
            isic_code=normalized_isic,
            mcc_code=mcc_code,
        )

    def _load_local_crosswalk(self, source_system: str) -> dict[str, tuple[str, str]]:
        if source_system not in LOCAL_CROSSWALKS:
            raise TaxonomyMappingError(f"Unsupported source code system: {source_system}.")
        if source_system not in self._local_crosswalk_cache:
            filename = LOCAL_CROSSWALKS[source_system]
            self._local_crosswalk_cache[source_system] = load_local_to_isic_crosswalk(
                self.crosswalk_dir / filename,
                source_system,
            )
        return self._local_crosswalk_cache[source_system]

    def _load_isic_to_mcc(self) -> dict[str, tuple[str, str]]:
        if self._isic_to_mcc_cache is None:
            self._isic_to_mcc_cache = load_isic_to_mcc_crosswalk(
                self.crosswalk_dir / "isic_to_mcc.csv"
            )
        return self._isic_to_mcc_cache
