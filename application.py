from __future__ import annotations

import duckdb
from dash import Dash

from app.callbacks import register_callbacks
from app.layout import build_shell
from app.repository import AnalyticsRepository
from pipeline.config import Settings


def create_dashboard() -> Dash:
    settings = Settings.load()
    if not settings.duckdb_path.exists():
        raise RuntimeError("Analytics database not found. Run: run.cmd -m pipeline build")

    repository = AnalyticsRepository(settings.duckdb_path)
    metadata = repository.metadata()
    options = repository.filter_options()

    dashboard = Dash(
        __name__,
        title="Mercora | Commerce Intelligence",
        suppress_callback_exceptions=True,
        update_title="Mercora | Loading...",
    )
    dashboard.layout = build_shell(
        options,
        metadata["source_start_date"],
        metadata["analysis_end_date"],
    )
    register_callbacks(
        dashboard,
        repository,
        settings.processed_dir / "quality_report.json",
        metadata["analysis_end_date"],
    )

    @dashboard.server.get("/health")
    def health():
        # Check the live, read-only snapshot rather than echoing startup metadata.
        # This is a bounded readiness probe, not the full release validation.
        headers = {"Cache-Control": "no-store"}
        try:
            with duckdb.connect(str(settings.duckdb_path), read_only=True) as db:
                row = db.execute(
                    """
                    select analysis_end_date
                    from build_metadata
                    where analysis_end_date is not null
                      and exists (select 1 from mart_sales_lines)
                      and exists (select 1 from mart_customer_orders)
                    limit 1
                    """
                ).fetchone()
        except (duckdb.Error, OSError):
            row = None
        if row is None:
            return {"status": "unavailable"}, 503, headers
        return {"status": "ok", "source_end_date": str(row[0])}, 200, headers

    return dashboard


app = create_dashboard()
server = app.server
