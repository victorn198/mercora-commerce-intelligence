"""Local snapshot microbenchmark; run from repository root with python -m tools.benchmark_dashboard."""
import argparse
import json
import platform
import statistics
from datetime import timedelta
from importlib.metadata import version
from time import perf_counter

import duckdb

from app.callbacks import _command_page
from app.repository import AnalyticsRepository, FilterState
from pipeline.config import Settings


def timed(fn, count):
    fn()  # Warm each workload independently; report medians, not a single fast run.
    samples = []
    for _ in range(count):
        start = perf_counter()
        fn()
        samples.append((perf_counter() - start) * 1000)
    return round(statistics.median(samples), 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=7)
    rounds = parser.parse_args().rounds
    if not 3 <= rounds <= 101:
        parser.error("use 3–101 rounds")
    settings = Settings.load()
    repo = AnalyticsRepository(settings.duckdb_path)
    parquet = str(settings.processed_dir / "mart_sales_lines.parquet")

    with duckdb.connect(str(settings.duckdb_path), read_only=True) as db:
        end = db.execute("SELECT analysis_end_date FROM build_metadata").fetchone()[0]
        window = [end - timedelta(days=29), end]
        aggregate = "SELECT count(*), round(sum(item_revenue), 2) FROM {} WHERE purchase_date BETWEEN ? AND ?"

        def native():
            return db.execute(aggregate.format("mart_sales_lines"), window).fetchone()

        def columnar():
            return db.execute(aggregate.format("read_parquet(?)"), [parquet, *window]).fetchone()

        expected = native()
        if expected != columnar():
            raise ValueError("Database and Parquet disagree for the same date slice")
        storage = {"duckdb_sql": timed(native, rounds), "parquet_sql": timed(columnar, rounds)}
    # No artificial shared database connection for the application timings.
    state = FilterState(as_of=end, window_days=30)
    results = {
        "python": platform.python_version(), "duckdb": version("duckdb"),
        "dash": version("dash"), "rounds_after_warmup": rounds,
        "as_of": str(end), "days": 30, "item_rows": expected[0], "item_revenue_brl": expected[1],
        "median_ms": {
            **storage,
            "repository_current_and_previous_kpis": timed(lambda: repo.current_and_previous_kpis(state), rounds),
            "server_command_component": timed(lambda: _command_page(repo, state), rounds),
        },
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
