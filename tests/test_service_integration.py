from __future__ import annotations

import pytest
import respx
from httpx import Response

from company_resolver.service import search_companies, update_country
from tests.helpers import make_zip_bytes


@pytest.mark.parametrize(
    ("country", "envs", "responses", "query", "expected_name"),
    [
        (
            "FR",
            {"COMPANY_RESOLVER_FR_SOURCE_URL": "https://example.test/fr.zip"},
            {
                "https://example.test/fr.zip": Response(
                    200,
                    content=make_zip_bytes(
                        {
                            "StockUniteLegale.csv": "\n".join(
                                [
                                    "siren,statutDiffusionUniteLegale,denominationUniteLegale,denominationUsuelle1UniteLegale,denominationUsuelle2UniteLegale,denominationUsuelle3UniteLegale,nomUniteLegale,nomUsageUniteLegale,prenom1UniteLegale,prenomUsuelUniteLegale,activitePrincipaleUniteLegale",
                                    "123456789,O,Tech Innovators FR,,,,,,,,6201Z",
                                ]
                            )
                        }
                    ),
                )
            },
            "Tech",
            "Tech Innovators FR",
        ),
        (
            "US",
            {"COMPANY_RESOLVER_US_SOURCE_URL": "https://example.test/us.zip"},
            {
                "https://example.test/us.zip": Response(
                    200,
                    content=make_zip_bytes(
                        {
                            "CIK0000001234.json": (
                                '{"cik":"1234","name":"Tech Innovators US","sic":"7372"}'
                            )
                        }
                    ),
                )
            },
            "Tech",
            "Tech Innovators US",
        ),
        (
            "UK",
            {"COMPANY_RESOLVER_UK_SOURCE_URL": "https://example.test/uk.zip"},
            {
                "https://example.test/uk.zip": Response(
                    200,
                    content=make_zip_bytes(
                        {
                            "BasicCompanyData.csv": "\n".join(
                                [
                                    "CompanyNumber,CompanyName,SICCode.SicText_1,SICCode.SicText_2,SICCode.SicText_3,SICCode.SicText_4",
                                    '12345678,Tech Innovators UK,"7372 - Prepackaged software",,,',
                                ]
                            )
                        }
                    ),
                )
            },
            "Tech",
            "Tech Innovators UK",
        ),
        (
            "BR",
            {
                "COMPANY_RESOLVER_BR_EMPRESAS_URL": "https://example.test/empresas.csv",
                "COMPANY_RESOLVER_BR_ESTABELECIMENTOS_URL": "https://example.test/estabelecimentos.csv",
            },
            {
                "https://example.test/empresas.csv": Response(
                    200, text="12345678;Tech Brasil LTDA\n"
                ),
                "https://example.test/estabelecimentos.csv": Response(
                    200,
                    text="12345678;0001;95;1;;;;;;;;6201501\n",
                ),
            },
            "Tech",
            "Tech Brasil LTDA",
        ),
        (
            "JP",
            {
                "COMPANY_RESOLVER_JP_SOURCE_URL": "https://example.test/jp.csv",
                "COMPANY_RESOLVER_JP_ENRICHMENT_URL": "https://api.example.test/jp",
                "GBIZINFO_API_TOKEN": "token",
            },
            {
                "https://example.test/jp.csv": Response(
                    200,
                    text="corporate_number,name\n1234567890123,Tech Innovators JP\n",
                ),
                "https://api.example.test/jp/1234567890123": Response(
                    200, json={"industryCode": "3911"}
                ),
            },
            "Tech",
            "Tech Innovators JP",
        ),
        (
            "LU",
            {"COMPANY_RESOLVER_LU_SOURCE_URL": "https://example.test/lu.csv"},
            {
                "https://example.test/lu.csv": Response(
                    200,
                    text="id,name,nace\nlu-1,Tech Innovators LU,6201\n",
                )
            },
            "Tech",
            "Tech Innovators LU",
        ),
    ],
)
@respx.mock
def test_update_and_search_round_trip(
    runtime_home,
    monkeypatch: pytest.MonkeyPatch,
    country: str,
    envs: dict[str, str],
    responses: dict[str, Response],
    query: str,
    expected_name: str,
) -> None:
    for key, value in envs.items():
        monkeypatch.setenv(key, value)
    for url, response in responses.items():
        respx.get(url).mock(return_value=response)

    result = update_country(country)
    search_result = search_companies(query, country=country)

    assert result.rows_loaded == 1
    assert result.rows_skipped == 0
    assert search_result.match_count == 1
    assert search_result.matches[0].name == expected_name
    assert search_result.matches[0].mcc_code == "5734"


@respx.mock
def test_luxembourg_update_fails_on_aggregate_source(
    runtime_home,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("COMPANY_RESOLVER_LU_SOURCE_URL", "https://example.test/lu.csv")
    respx.get("https://example.test/lu.csv").mock(
        return_value=Response(200, text="id,name\n1,Aggregate\n")
    )

    with pytest.raises(Exception) as exc_info:
        update_country("LU")

    assert "company-level id, name, and nace columns" in str(exc_info.value)
