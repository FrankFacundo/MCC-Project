"""Country adapter registry."""

from __future__ import annotations

from company_resolver.config import AppPaths
from company_resolver.exceptions import ConfigurationError
from company_resolver.models import SupportedCountry
from company_resolver.sources.base import CountryAdapter
from company_resolver.sources.br import BrazilAdapter
from company_resolver.sources.fr import FranceAdapter
from company_resolver.sources.jp import JapanAdapter
from company_resolver.sources.lu import LuxembourgAdapter
from company_resolver.sources.uk import UnitedKingdomAdapter
from company_resolver.sources.us import UnitedStatesAdapter


def get_adapter(country: str, paths: AppPaths) -> CountryAdapter:
    """Return the adapter registered for a supported country."""
    normalized = country.upper()
    adapter_map: dict[str, type[CountryAdapter]] = {
        SupportedCountry.BR.value: BrazilAdapter,
        SupportedCountry.FR.value: FranceAdapter,
        SupportedCountry.JP.value: JapanAdapter,
        SupportedCountry.LU.value: LuxembourgAdapter,
        SupportedCountry.UK.value: UnitedKingdomAdapter,
        SupportedCountry.US.value: UnitedStatesAdapter,
    }
    try:
        return adapter_map[normalized](paths)
    except KeyError as exc:
        supported = ", ".join(sorted(adapter_map))
        raise ConfigurationError(
            f"Unsupported country {country!r}. Expected one of: {supported}."
        ) from exc
