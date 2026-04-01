from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def runtime_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Configure runtime filesystem environment for isolated tests."""
    home = tmp_path / "runtime"
    monkeypatch.setenv("COMPANY_RESOLVER_HOME", str(home))
    monkeypatch.setenv("COMPANY_RESOLVER_DB_PATH", str(home / "company_resolver.db"))
    return home
