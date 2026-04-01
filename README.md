# company-resolver

`company-resolver` is a local Python package and CLI for ingesting official company registries,
standardizing each company activity code to `ISIC Rev.4 -> MCC`, and searching the resulting
SQLite database through FTS5.

## Install

```bash
python -m pip install -e '.[dev]'
```

## Commands

```bash
resolver update --country FR
resolver search "Tech Innovators" --country FR --limit 5
```

## Runtime layout

By default the package stores data under `platformdirs.user_data_dir("company-resolver")`:

- `downloads/`: raw downloaded source archives
- `staging/`: extracted intermediate files
- `company_resolver.db`: SQLite database with FTS5 index

Override with:

- `COMPANY_RESOLVER_HOME`
- `COMPANY_RESOLVER_DB_PATH`

## Source configuration

Adapters accept environment overrides for their upstream datasets so deployments can pin exact
official URLs without changing code.

- `COMPANY_RESOLVER_FR_SOURCE_URL`
- `COMPANY_RESOLVER_LU_SOURCE_URL`
- `COMPANY_RESOLVER_US_SOURCE_URL`
- `COMPANY_RESOLVER_UK_SOURCE_URL`
- `COMPANY_RESOLVER_BR_EMPRESAS_URL`
- `COMPANY_RESOLVER_BR_ESTABELECIMENTOS_URL`
- `COMPANY_RESOLVER_JP_SOURCE_URL`
- `COMPANY_RESOLVER_JP_ENRICHMENT_URL`
- `GBIZINFO_API_TOKEN`

Luxembourg is intentionally source-contract driven: the configured public dataset must expose
company-level `id`, `name`, and `nace` columns or the update will fail with a clear error.
