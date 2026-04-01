"""Typer CLI entrypoint."""

from __future__ import annotations

import orjson
import typer

from company_resolver.exceptions import CompanyResolverError
from company_resolver.service import search_companies, update_country

app = typer.Typer(add_completion=False, no_args_is_help=True, pretty_exceptions_enable=False)


def _emit_json(payload: object, *, err: bool = False) -> None:
    typer.echo(orjson.dumps(payload, option=orjson.OPT_INDENT_2).decode("utf-8"), err=err)


@app.command("update")
def update_command(
    country: str = typer.Option(..., "--country", "-c", help="Two-letter country code."),
) -> None:
    """Download, normalize, and refresh one country."""
    try:
        result = update_country(country)
    except CompanyResolverError as exc:
        _emit_json({"error": {"type": exc.__class__.__name__, "message": str(exc)}}, err=True)
        raise typer.Exit(code=1) from exc
    _emit_json(result.model_dump(mode="json"))


@app.command("search")
def search_command(
    query: str = typer.Argument(..., help="Company name or prefix."),
    country: str | None = typer.Option(None, "--country", "-c", help="Optional country filter."),
    limit: int = typer.Option(10, "--limit", "-l", min=1, max=100, help="Maximum matches."),
) -> None:
    """Search the local registry index."""
    try:
        result = search_companies(query=query, country=country, limit=limit)
    except CompanyResolverError as exc:
        _emit_json({"error": {"type": exc.__class__.__name__, "message": str(exc)}}, err=True)
        raise typer.Exit(code=1) from exc
    _emit_json(result.model_dump(mode="json"))


def main() -> None:
    """Console script entrypoint."""
    app()
