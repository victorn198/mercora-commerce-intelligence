# Snapshot: produce and verify the commerce marts

**Inputs.** For investigation, start with the [published DuckDB and marts](../../../data/processed/) and [metric dictionary](../../METRIC_DICTIONARY.md); no download is needed. For a rebuild only, use the Olist files expected by [pipeline configuration](../../../pipeline/config.py) and observe the [data terms](../../../DATA_LICENSE.md).

**Process.** Trace the field through [base dimensions/facts](../../../sql/01_model.sql), then [analytical marts](../../../sql/02_marts.sql). Check the join grain before changing an aggregation: an order can have multiple item and payment rows. The [builder](../../../pipeline/build.py) copies an explicit allowlist of tables from the working DB to the published DB. Rebuild in a disposable checkout: `python -m pipeline build` replaces existing products.

**Outputs.** The runtime reads [commerce_app.duckdb](../../../data/processed/commerce_app.duckdb), not the intermediate commerce.duckdb. The four Parquet marts and [manifest](../../../data/processed/build_manifest.json) are build products; do not hand-edit them to make a check pass.

**Check.** From the repo root run `python -m pipeline validate` and `python -m pytest -q tests/test_pipeline.py tests/test_metrics.py`. Review the [quality report](../../../data/processed/quality_report.json): a failed reconciliation or a sensitive identifier in the published schema stops handoff to the [dashboard](../dashboard/CONTEXT.md).
