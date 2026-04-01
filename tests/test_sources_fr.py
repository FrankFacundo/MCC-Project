from __future__ import annotations

from pathlib import Path

from company_resolver.config import AppPaths
from company_resolver.sources.fr import FranceAdapter


def test_france_adapter_drops_private_records(tmp_path: Path) -> None:
    csv_path = tmp_path / "StockUniteLegale.csv"
    csv_path.write_text(
        "\n".join(
            [
                "siren,statutDiffusionUniteLegale,denominationUniteLegale,denominationUsuelle1UniteLegale,denominationUsuelle2UniteLegale,denominationUsuelle3UniteLegale,nomUniteLegale,nomUsageUniteLegale,prenom1UniteLegale,prenomUsuelUniteLegale,activitePrincipaleUniteLegale",
                "123456789,O,Tech Innovators,,,,,,,,6201Z",
                "987654321,P,Private Person,,,,Doe,,Jane,,6201Z",
            ]
        ),
        encoding="utf-8",
    )
    adapter = FranceAdapter(
        AppPaths(tmp_path, tmp_path / "downloads", tmp_path / "staging", tmp_path / "db.sqlite")
    )

    rows = [row for batch in adapter.normalize_batches([csv_path]) for row in batch]

    assert [row.source_id for row in rows] == ["123456789"]
    assert rows[0].name == "Tech Innovators"
