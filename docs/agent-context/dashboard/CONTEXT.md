# Dashboard: change an interaction without changing the underlying metric

**Inputs.** Use the [published snapshot](../../../data/processed/), [analytics repository](../../../app/repository.py) and [metric definitions](../../../app/metric_definitions.py). Read the [metric dictionary](../../METRIC_DICTIONARY.md) before changing a label that implies a different denominator.

**Process.** Start at the [Dash composition root](../../../application.py). Trace the affected control from [layout](../../../app/layout.py) through [callbacks](../../../app/callbacks.py) to the repository, then the [figures](../../../app/figures.py) or [components](../../../app/components.py). Update both locales in [i18n](../../../app/i18n.py). If the table itself is wrong, switch to the [snapshot contract](../snapshot/CONTEXT.md).

**Outputs.** Update only the affected application, test and documentation files. For an intentional release, use the [package builder](../../../pipeline/package.py) and [deployment guide](../../DEPLOYMENT.md); review its explicit asset/module list when adding a runtime file. Packaging stages and validates a local artifact before replacing the previous bundle; it does not publish.

**Check.** Run `python -m pytest -q tests/test_app.py tests/test_i18n.py tests/test_package.py`. For interaction changes, run `python app.py` and reproduce the affected filter in both languages; the [browser test](../../../tests/test_browser.py) is opt-in with `RUN_BROWSER_E2E=1` and a compatible browser/driver. Record the filter, expected value and observed value; a successful health check alone is insufficient.


**Editorial dashboard.** The two source contracts for styling are the [Tabler provenance and reproducible extraction](../../TABLER_PROVENANCE.md) and Mercora's [theme](../../../assets/styles.css). Keep the external declarations scoped and their notices in the runtime allowlist. Dashboard story functions consume only the current page's query results. Follow [decision briefs](../../../app/decision_briefs.py) for narrative selection and [workspace tools](../../../app/workspace_tools.py) for the comparison export and stable row identities. A blank cohort month is not 0%; a missing denominator is not a poor result. Verify 1-day, filtered-empty and historical cases in both languages. Explicitly separate local review evidence from the older public deployment.

**Stakeholder-visible checks:** the [source oracle](../../../audit/README.md) exercises actual KPI components in both locales and tests the published denominators. A buyer with only canceled orders is not evidence of a new paying customer. The retention label is owned by that explicit business distinction.
