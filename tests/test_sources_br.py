from __future__ import annotations

from pathlib import Path

from company_resolver.config import AppPaths
from company_resolver.sources.br import BrazilAdapter


def test_brazil_adapter_joins_empresas_and_headquarters(tmp_path: Path) -> None:
    empresas_path = tmp_path / "Empresas0.csv"
    empresas_path.write_text("12345678;Tech Brasil LTDA\n", encoding="utf-8")
    estabelecimentos_path = tmp_path / "Estabelecimentos0.csv"
    estabelecimentos_path.write_text(
        ";".join(
            [
                "12345678",
                "0001",
                "95",
                "1",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "6201501",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    adapter = BrazilAdapter(
        AppPaths(tmp_path, tmp_path / "downloads", tmp_path / "staging", tmp_path / "db.sqlite")
    )

    rows = [
        row
        for batch in adapter.normalize_batches([empresas_path, estabelecimentos_path])
        for row in batch
    ]

    assert len(rows) == 1
    assert rows[0].source_id == "12345678000195"
    assert rows[0].original_code == "6201501"
