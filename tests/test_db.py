from __future__ import annotations

from pathlib import Path

from company_resolver.db import Database
from company_resolver.models import PersistedCompanyRow


def test_database_initializes_and_refreshes_country(tmp_path: Path) -> None:
    database = Database(tmp_path / "resolver.db")
    database.initialize()

    rows_loaded = database.replace_country_rows(
        country="FR",
        row_batches=[
            [
                PersistedCompanyRow(
                    country="FR",
                    source_id="123456789",
                    name="Tech Innovators SAS",
                    original_code="6201Z",
                    mcc_code="5734",
                )
            ]
        ],
        rows_skipped=2,
        downloaded_files=["/tmp/fr.zip"],
        duration_seconds=1.2,
    )

    assert rows_loaded == 1
    with database.connect() as connection:
        company_count = connection.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        ingest_runs = connection.execute(
            "SELECT rows_loaded, rows_skipped FROM ingest_runs"
        ).fetchone()

    assert company_count == 1
    assert tuple(ingest_runs) == (1, 2)
