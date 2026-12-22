from __future__ import annotations

import json
import tempfile
from contextlib import ExitStack
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from .config import Settings
from .download import source_is_complete
from .publish import publish_files, writer_lock
from .snapshot import MARTS, PUBLISHED_TABLES, make_manifest
from .validate import run_validation


def _sql(path: Path, settings: Settings) -> str:
    raw_dir = settings.raw_dir.as_posix().replace("'", "''")
    return path.read_text(encoding="utf-8").replace("{{RAW_DIR}}", raw_dir)


def _build_staged(settings: Settings) -> None:
    sql_dir = settings.root / "sql"
    with duckdb.connect(str(settings.build_duckdb_path)) as connection:
        connection.execute("PRAGMA threads=4")
        for script in (
            "01_model.sql",
            "02_marts.sql",
            "03_history.sql",
            "04_snapshot.sql",
        ):
            connection.execute(_sql(sql_dir / script, settings))
        connection.execute(
            """
            create or replace table build_metadata as
            select
                ?::timestamp as built_at_utc,
                date '2016-09-04' as source_start_date,
                date '2018-08-31' as analysis_end_date,
                'Olist Brazilian E-Commerce Public Dataset' as source_name,
                'CC BY-NC-SA 4.0' as source_license
            """,
            [datetime.now(UTC).replace(tzinfo=None)],
        )
        for table in MARTS:
            connection.execute(
                f"copy {table} to ? (format parquet, compression zstd)",
                [str(settings.processed_dir / f"{table}.parquet")],
            )

    with duckdb.connect(str(settings.duckdb_path)) as published:
        source = settings.build_duckdb_path.as_posix().replace("'", "''")
        published.execute(f"attach '{source}' as source (read_only)")
        for table in PUBLISHED_TABLES:
            published.execute(f"create table {table} as select * from source.{table}")
        published.execute("detach source")
        published.execute(_sql(sql_dir / "03_history.sql", settings))
        published.execute("checkpoint")
    with duckdb.connect(str(settings.duckdb_path), read_only=True) as published:
        manifest = make_manifest(published, settings)
    (settings.processed_dir / "build_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    run_validation(settings)


def build_database(settings: Settings) -> None:
    settings.processed_dir.mkdir(parents=True, exist_ok=True)
    settings.duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    settings.build_duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    if settings.duckdb_path.name in {
        "build_manifest.json",
        "quality_report.json",
        *(f"{name}.parquet" for name in MARTS),
    }:
        raise ValueError("Published database name collides with a snapshot artifact")
    if settings.build_duckdb_path.resolve() == settings.duckdb_path.resolve():
        raise ValueError(
            "Published database must be separate from the private working database"
        )
    # Stage next to each destination, including a custom DUCKDB_PATH on another volume.
    with writer_lock(settings.processed_dir / ".build.lock"), ExitStack() as stack:
        if not source_is_complete(settings.raw_dir):
            raise ValueError(
                "Incomplete or changed Olist source release; run python -m pipeline download"
            )

        def stage(parent: Path) -> Path:
            return Path(
                stack.enter_context(
                    tempfile.TemporaryDirectory(prefix=".mercora-", dir=parent)
                )
            )

        processed = stage(settings.processed_dir)
        staged = replace(
            settings,
            processed_dir=processed,
            build_duckdb_path=stage(settings.build_duckdb_path.parent)
            / settings.build_duckdb_path.name,
            duckdb_path=stage(settings.duckdb_path.parent) / settings.duckdb_path.name,
        )
        _build_staged(staged)
        # Commit the evidence/manifest last. Readers see either old or new bytes per file.
        files = [
            (staged.build_duckdb_path, settings.build_duckdb_path),
            (staged.duckdb_path, settings.duckdb_path),
        ]
        files.extend(
            (processed / f"{t}.parquet", settings.processed_dir / f"{t}.parquet")
            for t in MARTS
        )
        files.extend(
            (processed / name, settings.processed_dir / name)
            for name in ("quality_report.json", "build_manifest.json")
        )
        publish_files(files)
