<p align="center">
  <img src="assets/logo.svg" width="54" alt="Mercora Commerce Intelligence">
</p>

<h1 align="center">Mercora Commerce Intelligence</h1>

<p align="center">
  A decision-focused commerce analytics product for revenue, retention, delivery, and data trust.
</p>

<p align="center">
  <a href="https://ba9ba428-78e2-4e6e-ac79-8a6dfe44fc99.plotly.app/"><strong>Previous public release</strong></a>
  · <a href="README.pt.md">Português</a>
  · <a href="docs/DEMO_GUIDE.md">90-second demo guide</a>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white">
  <img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-analytical%20layer-FFF000?logo=duckdb&logoColor=111">
  <img alt="Dash" src="https://img.shields.io/badge/Dash-Plotly-0B6BDC?logo=plotly&logoColor=white">
  <img alt="Tests" src="https://github.com/victorn198/mercora-commerce-intelligence/actions/workflows/ci.yml/badge.svg">
</p>

![Mercora Command Center](docs/images/en/command.png)

## What changed in this review

Start with **what changed in sales**, not a wall of KPIs. For the 30 days ending August 31, 2018, item revenue was R$74,400 below the preceding window. Expand **Compare periods** to inspect both date ranges and download their numbers with the active filters. Volume and average order value explain an arithmetic difference, not why people bought.

All five screens adapt real components from [Tabler 1.8.5](docs/TABLER_PROVENANCE.md). Drill from a revenue category into its products. In Retention, read cohort counts without hovering, open a queued customer's case, then return without losing the date. Select any result in Customers to inspect its orders. In Data Trust, check a metric's denominator and source before interpreting a zero.

**Review status:** screenshots below show this local revision. The public link still leads to the previous deployment. Run this checkout locally for the interactive version.

## Finance extension: close review in Excel and SQL

[Open the Excel workpaper](docs/finance/conferencia-pedidos.xlsx) · [Business case and reproduction](docs/finance/README.en.md). A separate order-grain review of the complete Olist source exposes missing payment/item records and signed discrepancies, with a three-case trace and independent raw-data verification. It is not a bank reconciliation or a claim of loss. No Excel Desktop/Power Query execution has been certified.

## The business challenge

Commerce leaders need to know **what changed, which components explain the numerical difference, and what to investigate next**. Raw order files make that difficult because revenue, payments, delivery events, reviews, and customers exist at different grains.

Mercora turns the anonymized Olist dataset into a daily decision product that answers:

- Which categories, sellers, and regions are driving revenue?
- Is weak delivery performance damaging customer experience?
- Which customer groups should be prioritized for recovery?
- Can users trust the numbers and trace how each metric is calculated?

## What the analysis found

| Finding | Business implication |
|---|---|
| On-time orders average **4.29 stars**, versus **2.27** for delayed orders | Prioritize high-revenue categories with declining on-time delivery before increasing acquisition spend |
| **2,887 of 94,990 eligible customers (3.04%)** purchased more than once | Build post-purchase journeys between 30 and 75 days after delivery |
| São Paulo generated **R$ 5.20M** in historical item revenue | Compare regions by efficiency and experience, not revenue volume alone |
| Five categories lead the revenue mix | Give these categories dedicated delivery, rating, and repurchase monitoring |

For a quick check, set the date to May 15, 2017 in Retention: the May cohort has 1,665 customers by then, rather than the 3,541 it will have at month-end. Future months are blank, not zero. See the complete [analysis and recommendations](docs/INSIGHTS.md).

## Decision workflow

The five workspaces follow a deliberate path from situation to action:

1. **Command Center** identifies deviations and priorities.
2. **Revenue Explorer** locates category, geography, seller, and payment drivers.
3. **Retention** separates acquisition from repeat behavior using cohorts and RFM.
4. **Customer Explorer** reaches anonymous customer and order detail.
5. **Data Trust** exposes lineage, grain, reconciliation, and metric definitions.

<p align="center">
  <img src="docs/images/en/revenue.png" width="49%" alt="Revenue Explorer">
  <img src="docs/images/en/retention.png" width="49%" alt="Retention analysis">
</p>

## Architecture and modeling

```mermaid
flowchart LR
    A[Olist CSV files] --> B[Python validation]
    B --> C[(DuckDB facts and dimensions)]
    C --> D[SQL analytical marts]
    D --> E[Dash and Plotly application]
    C --> F[Snapshot contract and reconciliation checks]
```

Orders, items, and payments remain separate facts. Item revenue is aggregated before one-to-many joins, preventing installments or multi-item orders from multiplying revenue.

**Snapshot coverage:** 99,441 orders, 96,096 anonymized customers, and 112,650 order items in the source facts. The customer lens includes non-cancelled/non-unavailable orders up to the selected purchase date; its final cutoff is August 31, 2018. Delivery and review outcomes are retrospective, not events known on that date.

## Engineering evidence

- Reproducible `download -> build -> validate -> serve` pipeline.
- DuckDB star-style model and SQL marts with explicit grain.
- Snapshot checks for uniqueness, integrity, reconciliation, date boundaries, and privacy.
- Automated tests covering metrics, filters, drill-down, localization, packaging, and startup.
- Portuguese and English interfaces with persistent language and direct links.
- Pseudonymized published marts; raw CSV files and local runtime data remain outside Git.

Explore the [data model](docs/DATA_MODEL.md), [metric dictionary](docs/METRIC_DICTIONARY.md), [QA report](docs/QA.md), and [deployment notes](docs/DEPLOYMENT.md).

## Run locally

```powershell
git clone https://github.com/victorn198/mercora-commerce-intelligence.git
cd mercora-commerce-intelligence
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
run.cmd -m pipeline validate
run.cmd app.py
```

Open `http://127.0.0.1:8050`. The repository includes the anonymous analytical snapshot required by the demo. Rebuilding from raw source files is documented in [DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Data and license

The analytical source is the [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed under CC BY-NC-SA 4.0. This non-commercial portfolio is not affiliated with Olist. Project code is available under the MIT License; dataset-derived artifacts remain subject to the source license.
