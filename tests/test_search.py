from __future__ import annotations

from pathlib import Path

from company_resolver.db import Database
from company_resolver.models import PersistedCompanyRow
from company_resolver.search import build_fts_query, search_companies


def test_build_fts_query_prefixes_terms() -> None:
    assert build_fts_query("Tech Innovators") == "tech* innovators*"


def test_search_orders_exact_match_before_prefix(tmp_path: Path) -> None:
    database = Database(tmp_path / "resolver.db")
    database.initialize()
    database.replace_country_rows(
        country="US",
        row_batches=[
            [
                PersistedCompanyRow(
                    country="US",
                    source_id="0000000001",
                    name="Tech Innovators",
                    original_code="7372",
                    mcc_code="5734",
                ),
                PersistedCompanyRow(
                    country="US",
                    source_id="0000000002",
                    name="Tech Innovators Holdings",
                    original_code="7372",
                    mcc_code="5734",
                ),
            ]
        ],
        rows_skipped=0,
        downloaded_files=[],
        duration_seconds=0.2,
    )

    response = search_companies(database, query="Tech Innovators", country="US")

    assert response.match_count == 2
    assert [match.source_id for match in response.matches] == ["0000000001", "0000000002"]
