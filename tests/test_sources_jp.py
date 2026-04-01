from __future__ import annotations

import pytest
import respx
from httpx import Response

from company_resolver.config import AppPaths
from company_resolver.exceptions import ConfigurationError
from company_resolver.models import NormalizedCompanyRow
from company_resolver.sources.jp import JapanAdapter


@pytest.mark.asyncio
async def test_japan_adapter_requires_api_token(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = JapanAdapter(
        AppPaths(tmp_path, tmp_path / "downloads", tmp_path / "staging", tmp_path / "db.sqlite")
    )

    with pytest.raises(ConfigurationError):
        await adapter.enrich_batch(
            [NormalizedCompanyRow(source_id="1234567890123", name="Tech KK", original_code=None)],
            client=None,  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
@respx.mock
async def test_japan_adapter_enriches_missing_jsic(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GBIZINFO_API_TOKEN", "token")
    monkeypatch.setenv("COMPANY_RESOLVER_JP_ENRICHMENT_URL", "https://api.example.test/jp")
    respx.get("https://api.example.test/jp/1234567890123").mock(
        return_value=Response(200, json={"industryCode": "3911"})
    )
    adapter = JapanAdapter(
        AppPaths(tmp_path, tmp_path / "downloads", tmp_path / "staging", tmp_path / "db.sqlite")
    )

    import httpx

    async with httpx.AsyncClient() as client:
        rows = await adapter.enrich_batch(
            [NormalizedCompanyRow(source_id="1234567890123", name="Tech KK", original_code=None)],
            client=client,
        )

    assert rows[0].original_code == "3911"
