---
name: verify-mercora
description: Reconcile Mercora amounts against a separate Olist oracle; distinguish official CSV revalidation, offline regression and browser rendering.
---
# Verify Mercora amounts

**Entry point & doctor.** Start from the repository root. Read [the feature map and semantic owner](../../../audit/README.md). Verify the snapshot exists at `data/processed/commerce_app.duckdb`, and use the project's Python with `requirements.txt`. This is a local check; no remote users, credentials or publication. Do not copy the application repository's metric query to define the expected value.

**Launch & drive.** Run `python -m audit.verify --report source-audit.json`. For a release/source concern, supply `--raw <directory-with-the-nine-official-CSVs>`. The verifier drives production components, not a shared user browser. For actual pointer/keyboard/locale checks use `RUN_BROWSER_E2E=1 python -m pytest -m browser` with matching Chrome and driver. No public service is updated by either command.

**Observe.** Read the report's mode, source witness hash, checked scopes and card count. Try `python -m pytest tests/test_independent_audit.py -q -s`; these corrupt disposable copies on purpose. Trace a failed label through the scope and semantic contract. Do not re-freeze the reference to silence a failure.

**Teardown & maintenance.** The SQLite build, disposable databases and test server have bounded lifetimes; preserve the JSON evidence at the requested output path. A new page, grain, scope or source version needs its own observable measure in the coverage map. The CSV re-fetch workflow is opt-in and may depend on Kaggle availability.
