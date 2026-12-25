# Mercora | Order and recorded-payment review

[Download Excel workpaper](conferencia-pedidos.xlsx) · [Portuguese detailed case](README.md) · [SQL](../../sql/05_finance_reconciliation.sql) · [Independent source witness](../../audit/finance-source-witness.json)

**Decision:** investigate missing source records before treating differences between recorded amounts as operational issues. In the complete historical Olist source (2016-09-04 to 2018-10-17, all statuses), 99,441 orders have BRL 16,008,872.12 of recorded payments, BRL 13,591,643.70 of item prices and BRL 2,251,909.54 of freight. Signed residual: **BRL 165,318.88**. BRL 162,448.49 of that net residual is in 776 orders missing item or payment rows; the 98,665 comparable orders have a net residual of BRL 2,870.39. None of these numbers establishes cash received, loss, fraud or receivables. The dataset lacks bank/settlement evidence and does not establish causes.

The workbook opens offline, contains all 1,352 review exceptions (including absent components with zero book residual), full-population month/status controls, actual Excel tables and formulas, and three auditable cases. All 99,441 rows can be exported into the same workpaper using:

```bash
pip install -r requirements.txt
python -m tools.finance_reconciliation --verify-only
python -m pipeline download
python -m tools.finance_reconciliation --raw data/raw --full --workbook conferencia-pedidos-completa.xlsx
```

All monetary computations are integer cents, at one row per order, with item and payment aggregates joined separately. Missing amounts stay blank; the whole-source book residual uses explicit zero-for-summation only. Comparable difference requires both components. Three cases and row-count/cent/digest controls trace to the official CSVs. The Python standard-library raw-source oracle is independent of DuckDB, Excel generation and application code.

The workbook is presented in Portuguese. [Power Query M recipe](Reconciliacao.m) imports the three original CSVs from a user-supplied local folder; it was not executed on Excel Desktop and is not an embedded refresh connection or PivotTable. See the detailed Portuguese guide for instructions, formula scope and validation. No live bank or dashboard claim is made.

Source: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Non-commercial portfolio case, not affiliated with Olist. The original CSVs are not distributed in this repository.
