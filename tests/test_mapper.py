from __future__ import annotations

from pathlib import Path

import pytest

from company_resolver.exceptions import TaxonomyMappingError
from company_resolver.mapper import TaxonomyMapper, load_local_to_isic_crosswalk


def test_mapper_resolves_naf_to_mcc() -> None:
    mapper = TaxonomyMapper()

    mapping = mapper.resolve_to_mcc("NAF", "62.01Z")

    assert mapping.isic_code == "6201"
    assert mapping.mcc_code == "5734"


def test_mapper_raises_on_unmapped_code() -> None:
    mapper = TaxonomyMapper()

    with pytest.raises(TaxonomyMappingError):
        mapper.resolve_to_mcc("NACE", "9999")


def test_crosswalk_loader_rejects_duplicate_conflicts(tmp_path: Path) -> None:
    path = tmp_path / "dup.csv"
    path.write_text(
        "\n".join(
            [
                "source_code,source_label,isic_code,isic_label",
                "7372,Software,6201,Computer programming activities",
                "7372,Software,6419,Other monetary intermediation",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(TaxonomyMappingError):
        load_local_to_isic_crosswalk(path, "SIC")


def test_crosswalk_loader_rejects_missing_columns(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("source_code,isic_code\n7372,6201\n", encoding="utf-8")

    with pytest.raises(TaxonomyMappingError):
        load_local_to_isic_crosswalk(path, "SIC")
