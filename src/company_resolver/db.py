"""SQLite storage and search primitives."""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from collections.abc import Iterable, Sequence
from pathlib import Path

from company_resolver.exceptions import DatabaseError
from company_resolver.models import CompanyRecord, PersistedCompanyRow


def normalize_search_text(value: str) -> str:
    """Normalize a company name for deterministic ranking and exact matching."""
    normalized = unicodedata.normalize("NFKD", value.casefold())
    without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", re.sub(r"[^0-9a-z]+", " ", without_marks)).strip()


class Database:
    """Thin wrapper around SQLite schema management and CRUD operations."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    @property
    def db_path(self) -> Path:
        """Return the underlying SQLite file path."""
        return self._db_path

    def connect(self) -> sqlite3.Connection:
        """Open a configured SQLite connection."""
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.db_path)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            connection.create_function(
                "normalize_name", 1, normalize_search_text, deterministic=True
            )
            return connection
        except sqlite3.Error as exc:
            raise DatabaseError(f"Failed to open SQLite database at {self.db_path}.") from exc

    def initialize(self) -> None:
        """Create the database schema if it does not exist."""
        schema = """
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country TEXT NOT NULL,
            source_id TEXT NOT NULL,
            name TEXT NOT NULL,
            original_code TEXT NOT NULL,
            mcc_code TEXT NOT NULL,
            UNIQUE(country, source_id)
        );

        CREATE TABLE IF NOT EXISTS ingest_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country TEXT NOT NULL,
            rows_loaded INTEGER NOT NULL,
            rows_skipped INTEGER NOT NULL,
            downloaded_files TEXT NOT NULL,
            duration_seconds REAL NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS companies_fts USING fts5(
            name,
            content='companies',
            content_rowid='id',
            tokenize='unicode61 remove_diacritics 2'
        );

        CREATE TRIGGER IF NOT EXISTS companies_ai AFTER INSERT ON companies BEGIN
            INSERT INTO companies_fts(rowid, name) VALUES (new.id, new.name);
        END;

        CREATE TRIGGER IF NOT EXISTS companies_ad AFTER DELETE ON companies BEGIN
            INSERT INTO companies_fts(companies_fts, rowid, name)
            VALUES ('delete', old.id, old.name);
        END;

        CREATE TRIGGER IF NOT EXISTS companies_au AFTER UPDATE ON companies BEGIN
            INSERT INTO companies_fts(companies_fts, rowid, name)
            VALUES ('delete', old.id, old.name);
            INSERT INTO companies_fts(rowid, name) VALUES (new.id, new.name);
        END;
        """
        with self.connect() as connection:
            try:
                connection.executescript(schema)
            except sqlite3.Error as exc:
                raise DatabaseError("Failed to initialize SQLite schema.") from exc

    def replace_country_rows(
        self,
        country: str,
        row_batches: Iterable[Sequence[PersistedCompanyRow]],
        rows_skipped: int,
        downloaded_files: list[str],
        duration_seconds: float,
    ) -> int:
        """Atomically replace a country's rows and persist ingest metadata."""
        rows_loaded = 0
        with self.connect() as connection:
            try:
                connection.execute("BEGIN")
                connection.execute("DELETE FROM companies WHERE country = ?", (country,))
                for batch in row_batches:
                    payload = [
                        (row.country, row.source_id, row.name, row.original_code, row.mcc_code)
                        for row in batch
                    ]
                    if not payload:
                        continue
                    connection.executemany(
                        """
                        INSERT INTO companies (country, source_id, name, original_code, mcc_code)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        payload,
                    )
                    rows_loaded += len(payload)
                connection.execute(
                    """
                    INSERT INTO ingest_runs (
                        country,
                        rows_loaded,
                        rows_skipped,
                        downloaded_files,
                        duration_seconds
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        country,
                        rows_loaded,
                        rows_skipped,
                        ",".join(downloaded_files),
                        duration_seconds,
                    ),
                )
                connection.commit()
                return rows_loaded
            except sqlite3.Error as exc:
                connection.rollback()
                raise DatabaseError(f"Failed to refresh rows for country {country}.") from exc

    def search(
        self, fts_query: str, query: str, country: str | None, limit: int
    ) -> list[CompanyRecord]:
        """Search the indexed company table through FTS5."""
        normalized_query = normalize_search_text(query)
        prefix_query = f"{normalized_query}%" if normalized_query else ""
        sql = """
        SELECT
            c.id,
            c.country,
            c.source_id,
            c.name,
            c.original_code,
            c.mcc_code
        FROM companies_fts
        JOIN companies c ON c.id = companies_fts.rowid
        WHERE companies_fts MATCH ?
          AND (? IS NULL OR c.country = ?)
        ORDER BY
            CASE
                WHEN normalize_name(c.name) = ? THEN 0
                WHEN normalize_name(c.name) LIKE ? THEN 1
                ELSE 2
            END,
            LENGTH(c.name),
            c.name
        LIMIT ?
        """
        with self.connect() as connection:
            try:
                rows = connection.execute(
                    sql,
                    (fts_query, country, country, normalized_query, prefix_query, limit),
                ).fetchall()
            except sqlite3.Error as exc:
                raise DatabaseError("Failed to execute FTS search.") from exc
        return [CompanyRecord.model_validate(dict(row)) for row in rows]
