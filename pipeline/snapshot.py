"""Contract shared by the builder and verifier; filenames never contain a machine path."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC
from pathlib import Path

import duckdb

from .config import Settings

MARTS = ("mart_orders", "mart_sales_lines", "mart_customers", "mart_cohorts")
PUBLISHED_TABLES = (
    "build_metadata",
    "dim_customers",
    "dim_date",
    "dim_geography",
    "dim_products",
    "dim_sellers",
    "fact_order_items",
    "fact_orders",
    "fact_payments",
    "fact_reviews",
    "mart_cohorts",
    "mart_customer_orders",
    "mart_customers",
    "mart_orders",
    "mart_sales_lines",
)


def _fingerprint(path: Path) -> dict:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return {"bytes": path.stat().st_size, "sha256": h.hexdigest()}


def make_manifest(connection, settings: Settings, built_at_utc=None) -> dict:
    if built_at_utc is None:
        built_at_utc = connection.execute(
            "select built_at_utc from build_metadata"
        ).fetchone()[0]
    if built_at_utc.tzinfo is None:
        built_at_utc = built_at_utc.replace(tzinfo=UTC)
    paths = [settings.duckdb_path] + [
        settings.processed_dir / f"{name}.parquet" for name in MARTS
    ]
    return {
        "version": 1,
        "built_at_utc": built_at_utc.astimezone(UTC).isoformat(),
        "build_database": settings.build_duckdb_path.name,
        "published_database": settings.duckdb_path.name,
        "artifacts": {p.name: _fingerprint(p) for p in paths},
        "tables": {
            name: connection.execute(f"select count(*) from {name}").fetchone()[0]
            for name in PUBLISHED_TABLES
        },
    }


def _parquet_matches(connection, table: str, path: Path) -> bool:
    try:
        table_schema = connection.execute(f"select * from {table} limit 0").description
        file_schema = connection.execute(
            "select * from read_parquet(?) limit 0", [str(path)]
        ).description
        if [(c[0], c[1]) for c in table_schema] != [(c[0], c[1]) for c in file_schema]:
            return False
        # EXCEPT ALL catches edited values, extra rows, and changed duplicate multiplicities.
        return not connection.execute(
            f"""
            with parquet as (select * from read_parquet(?))
            select exists (
                (select * from {table} except all select * from parquet)
                union all
                (select * from parquet except all select * from {table})
            )
        """,
            [str(path)],
        ).fetchone()[0]
    except (duckdb.Error, OSError):
        return False


def _historical_queries_available(connection) -> bool:
    # File hashes alone cannot prove the published database can serve the dashboard.
    # Probe a real historical cutoff on both runtime table macros, with their public schemas.
    try:
        for macro, table in (
            ("customers_at", "mart_customers"),
            ("cohorts_at", "mart_cohorts"),
        ):
            expected = connection.execute(f"select * from {table} limit 0").description
            query = connection.execute(
                f"select * from {macro}(date '2018-03-31') limit 1"
            )
            if query.description != expected or query.fetchone() is None:
                return False
    except duckdb.Error:
        return False
    return True


def snapshot_checks(connection, settings: Settings) -> dict[str, bool]:
    actual = {
        r[0]
        for r in connection.execute(
            "select table_name from information_schema.tables where table_schema='main' and table_type='BASE TABLE'"
        ).fetchall()
    }
    checks = {"published_tables_exact": actual == set(PUBLISHED_TABLES)}
    checks["historical_queries_available"] = _historical_queries_available(connection)
    try:
        manifest = json.loads(
            (settings.processed_dir / "build_manifest.json").read_text(encoding="utf-8")
        )
        checks["manifest_matches_snapshot"] = manifest == make_manifest(
            connection, settings
        )
    except (OSError, ValueError, UnicodeError, duckdb.Error, TypeError, IndexError):
        checks["manifest_matches_snapshot"] = False
    for table in MARTS:
        checks[f"{table}_parquet_matches"] = _parquet_matches(
            connection, table, settings.processed_dir / f"{table}.parquet"
        )
    return checks
