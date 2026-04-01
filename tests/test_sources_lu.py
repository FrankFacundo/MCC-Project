from __future__ import annotations

from pathlib import Path

import pytest

from company_resolver.config import AppPaths
from company_resolver.exceptions import SourceContractError
from company_resolver.sources.lu import LuxembourgAdapter


def test_luxembourg_adapter_rejects_aggregate_source(tmp_path: Path) -> None:
    csv_path = tmp_path / "lu.csv"
    csv_path.write_text("id,name\n1,Aggregate only\n", encoding="utf-8")
    adapter = LuxembourgAdapter(
        AppPaths(tmp_path, tmp_path / "downloads", tmp_path / "staging", tmp_path / "db.sqlite")
    )

    with pytest.raises(SourceContractError):
        list(adapter.normalize_batches([csv_path]))
