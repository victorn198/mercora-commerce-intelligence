# Mercora: follow a metric from source to screen

The executable paths stay in place. The two contracts sit under documentation so that the package builder only ships explicitly listed runtime files, never these instructions.

| First observation | Start here | Hand off when |
| --- | --- | --- |
| Revenue or order counts disagree even with filters cleared | [Snapshot](docs/agent-context/snapshot/CONTEXT.md) | The published tables reconcile, but the screen still differs. |
| A filter, drill-down, locale or chart changes the result unexpectedly | [Dashboard](docs/agent-context/dashboard/CONTEXT.md) | The underlying table, not the screen query, has the wrong grain. |

**Sources of truth.** Use the [metric dictionary](docs/METRIC_DICTIONARY.md) for business meaning and the [data model](docs/DATA_MODEL.md) for grain. The [build manifest](data/processed/build_manifest.json) records the last build; the [quality report](data/processed/quality_report.json) records validation on the published database. Neither establishes that a later UI change works.

**Verification route.** For a cross-cutting change, use the [dashboard and pipeline QA guide](docs/QA.md) for independent business, browser and packaging checks. It records how the ICM routes and PStack review practices work together.

**Handoff.** In the change's PR, record the affected metric or interaction, the files changed, the check actually run and its result. Note any skipped checks; do not replace a failed gate with an older screenshot or QA report.

## When a number is questioned

[Independent Olist evidence](audit/README.md) owns the expected answers. Use [the verification skill](.agents/skills/verify-mercora/SKILL.md) and the metric contract before changing a dashboard rate. Guards: `python -m audit.verify` (official-source witness vs. artifacts + cards); `--raw data/raw` (strict full input replay); `tests/test_independent_audit.py` (one-cent and historical definition mutations). A report in offline mode is not evidence of a new raw-file read.
