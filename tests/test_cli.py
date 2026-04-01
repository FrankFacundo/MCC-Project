from __future__ import annotations

import httpx
import pytest
import respx
from httpx import Response
from typer.testing import CliRunner

from company_resolver.cli import app
from company_resolver.db import Database
from company_resolver.models import PersistedCompanyRow

runner = CliRunner()


def test_search_cli_returns_json(runtime_home) -> None:
    database = Database(runtime_home / "company_resolver.db")
    database.initialize()
    database.replace_country_rows(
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
        rows_skipped=0,
        downloaded_files=[],
        duration_seconds=0.1,
    )

    result = runner.invoke(app, ["search", "Tech Innovators", "--country", "FR"])

    assert result.exit_code == 0
    assert '"match_count": 1' in result.stdout
    assert '"mcc_code": "5734"' in result.stdout


def test_update_cli_rejects_invalid_country(runtime_home) -> None:
    result = runner.invoke(app, ["update", "--country", "ZZ"])

    assert result.exit_code == 1
    assert '"type": "ConfigurationError"' in result.stderr


@respx.mock
def test_update_cli_reports_missing_japan_credentials(
    runtime_home, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("COMPANY_RESOLVER_JP_SOURCE_URL", "https://example.test/jp.csv")
    respx.get("https://example.test/jp.csv").mock(
        return_value=Response(200, text="corporate_number,name\n1234567890123,Tech KK\n")
    )

    result = runner.invoke(app, ["update", "--country", "JP"])

    assert result.exit_code == 1
    assert '"GBIZINFO_API_TOKEN must be set for JP updates."' in result.stderr


@respx.mock
def test_update_cli_reports_network_timeout(runtime_home, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMPANY_RESOLVER_FR_SOURCE_URL", "https://example.test/fr.zip")
    respx.get("https://example.test/fr.zip").mock(side_effect=httpx.ReadTimeout("timed out"))

    result = runner.invoke(app, ["update", "--country", "FR"])

    assert result.exit_code == 1
    assert '"type": "NetworkDownloadError"' in result.stderr
