"""Stakeholder explanations must match source facts, not just repeat a KPI label."""
from datetime import date

import pytest
from dash import html

from app.metric_definitions import calculation_notes
from app.repository import AnalyticsRepository, FilterState
from pipeline.config import Settings


def flatten(node):
    if isinstance(node, str):
        return node
    if isinstance(node, (list, tuple)):
        return "".join(map(flatten, node))
    return flatten(node.children) if hasattr(node, "children") else ""


@pytest.fixture(scope="module")
def repo():
    return AnalyticsRepository(Settings.load().duckdb_path)


def test_filtered_live_examples_match_independent_order_and_item_facts(repo):
    state = FilterState(date(2018, 8, 31))
    kpi = repo.kpis(state)
    with repo._connect() as db:
        records = db.execute("""
            with first_eligible as (
              select customer_key, min(purchase_date) first_day
              from fact_orders where order_status not in ('canceled','unavailable') group by 1
            )
            select count(*), count(distinct customer_key),
              count(*) filter(where cast(delivered_at as date) <= cast(estimated_delivery_at as date)),
              count(*) filter(where delivered_at is not null and estimated_delivery_at is not null),
              count(*) filter(where order_status in ('canceled','unavailable')),
              count(distinct customer_key) filter(where first_day < ?)
            from fact_orders left join first_eligible using(customer_key)
            where purchase_date between ? and ?
        """, [state.start_date, state.start_date, state.as_of]).fetchone()
        amount = db.execute("""
            select sum(price) from fact_order_items join fact_orders using(order_id)
            where purchase_date between ? and ?
        """, [state.start_date, state.as_of]).fetchone()[0]
    assert records == (6201, 6154, 5681, 6045, 88, 180)
    assert tuple(kpi[n] for n in ("orders", "active_customers", "on_time_orders", "delivery_evaluable",
                                  "cancelled_orders", "returning_customers")) == records
    assert kpi["revenue"] == pytest.approx(amount)
    pt = flatten(calculation_notes("command", "pt", state, kpi))
    en = flatten(calculation_notes("command", "en", state, kpi))
    for item in ("02/08/2018 → 31/08/2018", "R$ 814.132,53 ÷ 6.201 = R$ 131,29",
                 "5.681 ÷ 6.045 = 93,98%", "88 ÷ 6.201 = 1,42%", "180 ÷ 6.154 = 2,92%"):
        assert item in pt
    assert "5,681 ÷ 6,045 = 93.98%" in en and "not evidence of cause" in en


@pytest.mark.parametrize("state,witnesses", [
    (FilterState(date(2018,8,31),1), ["0 ÷ 0 = —","1 ÷ 1 = 100.00%","R$ 0.00 ÷ 1 = R$ 0.00"]),
    (FilterState(date(2018,8,31),1,customer_states=("RJ",)), ["R$ 0.00 ÷ 0 = —","Cancellation: 0 ÷ 0 = —"]),
    (FilterState(date(2018,8,22),1,customer_states=("MA",)), ["On-time delivery: 0 ÷ 1 = 0.00%"]),
])
def test_empty_unknown_and_observed_zero_are_distinct(repo, state, witnesses):
    copy = flatten(calculation_notes("revenue","en",state,repo.kpis(state)))
    assert all(witness in copy for witness in witnesses)


@pytest.mark.parametrize("page,topic", [("command","Volume effect"),("revenue","Payments ≠ revenue"),
    ("retention","future months stay blank"),("customers","RFM segments"),("trust","Missing data are not penalized")])
def test_native_accessible_bilingual_disclosures(page,topic):
    for lang,label in (("pt","Como calculamos estes números"),("en","How these numbers are calculated")):
        box = calculation_notes(page,lang)
        assert isinstance(box, html.Details) and box.id == f"calculation-notes-{page}"
        summary = box.children[0]
        assert isinstance(summary,html.Summary) and summary.children == label
        assert "Olist" in flatten(box)
        if lang == "en":
            assert topic in flatten(box)
