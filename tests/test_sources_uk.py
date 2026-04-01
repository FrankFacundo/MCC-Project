from __future__ import annotations

from pathlib import Path

from company_resolver.config import AppPaths
from company_resolver.sources.uk import UnitedKingdomAdapter


def test_uk_adapter_uses_first_populated_sic_code(tmp_path: Path) -> None:
    csv_path = tmp_path / "BasicCompanyData.csv"
    csv_path.write_text(
        "\n".join(
            [
                "CompanyNumber,CompanyName,SICCode.SicText_1,SICCode.SicText_2,SICCode.SicText_3,SICCode.SicText_4",
                '12345678,Tech Innovators Ltd,"7372 - Prepackaged software",,,',
            ]
        ),
        encoding="utf-8",
    )
    adapter = UnitedKingdomAdapter(
        AppPaths(tmp_path, tmp_path / "downloads", tmp_path / "staging", tmp_path / "db.sqlite")
    )

    rows = [row for batch in adapter.normalize_batches([csv_path]) for row in batch]

    assert len(rows) == 1
    assert rows[0].source_id == "12345678"
    assert rows[0].original_code == "7372"
