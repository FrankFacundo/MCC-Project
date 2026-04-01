"""Shared Pydantic and dataclass models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class SupportedCountry(StrEnum):
    """Supported country codes."""

    BR = "BR"
    FR = "FR"
    JP = "JP"
    LU = "LU"
    UK = "UK"
    US = "US"


class CompanyRecord(BaseModel):
    """Search result row returned to callers."""

    model_config = ConfigDict(frozen=True)

    id: int
    country: str
    source_id: str
    name: str
    original_code: str
    mcc_code: str


class SearchResponse(BaseModel):
    """Top-level search response."""

    model_config = ConfigDict(frozen=True)

    query: str
    country: str | None = None
    match_count: int = Field(ge=0)
    matches: list[CompanyRecord]


class UpdateResult(BaseModel):
    """Top-level update response."""

    model_config = ConfigDict(frozen=True)

    country: str
    rows_loaded: int = Field(ge=0)
    rows_skipped: int = Field(ge=0)
    downloaded_files: list[str]
    duration_seconds: float = Field(ge=0.0)


@dataclass(slots=True, frozen=True)
class NormalizedCompanyRow:
    """Normalized registry row before persistence."""

    source_id: str
    name: str
    original_code: str | None


@dataclass(slots=True, frozen=True)
class PersistedCompanyRow:
    """Fully mapped row ready for SQLite insertion."""

    country: str
    source_id: str
    name: str
    original_code: str
    mcc_code: str
