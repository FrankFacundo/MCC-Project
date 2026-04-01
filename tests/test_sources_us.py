from __future__ import annotations

from pathlib import Path

from company_resolver.config import AppPaths
from company_resolver.sources.us import UnitedStatesAdapter


def test_us_adapter_extracts_sec_sic_records(tmp_path: Path) -> None:
    json_path = tmp_path / "CIK0000001234.json"
    json_path.write_text(
        '{"cik":"1234","name":"Tech Innovators Inc","sic":"7372"}', encoding="utf-8"
    )
    adapter = UnitedStatesAdapter(
        AppPaths(tmp_path, tmp_path / "downloads", tmp_path / "staging", tmp_path / "db.sqlite")
    )

    rows = [row for batch in adapter.normalize_batches([json_path]) for row in batch]

    assert len(rows) == 1
    assert rows[0].source_id == "0000001234"
    assert rows[0].original_code == "7372"
