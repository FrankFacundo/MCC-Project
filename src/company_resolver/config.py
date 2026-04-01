"""Runtime configuration helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_dir


@dataclass(slots=True, frozen=True)
class AppPaths:
    """Filesystem layout used by the package at runtime."""

    home: Path
    downloads_dir: Path
    staging_dir: Path
    db_path: Path

    def ensure(self) -> None:
        """Create runtime directories if they do not exist."""
        self.home.mkdir(parents=True, exist_ok=True)
        self.downloads_dir.mkdir(parents=True, exist_ok=True)
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)


def get_paths() -> AppPaths:
    """Resolve runtime filesystem paths from defaults and environment overrides."""
    configured_home = os.getenv("COMPANY_RESOLVER_HOME")
    home = (
        Path(configured_home).expanduser()
        if configured_home
        else Path(user_data_dir("company-resolver"))
    )
    configured_db = os.getenv("COMPANY_RESOLVER_DB_PATH")
    db_path = Path(configured_db).expanduser() if configured_db else home / "company_resolver.db"
    return AppPaths(
        home=home,
        downloads_dir=home / "downloads",
        staging_dir=home / "staging",
        db_path=db_path,
    )


def get_max_download_concurrency() -> int:
    """Return async download concurrency."""
    return int(os.getenv("COMPANY_RESOLVER_DOWNLOAD_CONCURRENCY", "4"))


def get_http_retries() -> int:
    """Return download retry count."""
    return int(os.getenv("COMPANY_RESOLVER_HTTP_RETRIES", "3"))


def get_http_timeout_seconds() -> float:
    """Return connect and read timeout in seconds."""
    return float(os.getenv("COMPANY_RESOLVER_HTTP_TIMEOUT_SECONDS", "30"))
