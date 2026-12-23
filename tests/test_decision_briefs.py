"""Real-snapshot witnesses for the five decision briefs, not a second source of KPIs."""
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from app.decision_briefs import (
    command_brief, revenue_brief, retention_brief, customer_brief, trust_brief, revenue_bridge
)
from app.repository import AnalyticsRepository, FilterState

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"


def visible(node):
    if isinstance(node, str):
        return node
    if isinstance(node, (list, tuple)):
        return " ".join(visible(child) for child in node)
    return visible(node.children) if hasattr(node, "children") else ""


@pytest.fixture(scope="module")
def repo():
    return AnalyticsRepository(DATA / "commerce_app.duckdb")


@pytest.mark.parametrize("lang,expected", [
    ("pt", ("R$ 74.400", "R$ 68.109", "R$ 6.291", "14,1%", "0,52%", "6.016", "180 de 6.154")),
    ("en", ("R$ 74,400", "R$ 68,109", "R$ 6,291", "14.1%", "0.52%", "6,016", "180 of 6,154")),
])
def test_actual_close(repo, lang, expected):
    state = FilterState(date(2018, 8, 31))
    cur, prev = repo.current_and_previous_kpis(state)
    bridge = revenue_bridge(cur, prev)
    assert sum(bridge) == pytest.approx(cur["revenue"] - prev["revenue"])
    command = visible(command_brief(state, cur, prev, lang))
    for token in expected[:3]:
        assert token in command
    revenue = visible(revenue_brief(state, cur, repo.breakdown(state, "category", 12), lang))
    assert expected[3] in revenue
    retention = visible(retention_brief(state, cur, repo.cohort_matrix(state.as_of), lang))
    for token in expected[4:]:
        assert token in retention
    assert "31" in retention
    assert "2018" in visible(customer_brief(state, lang))
    quality = json.loads((DATA / "quality_report.json").read_text())
    assert "21/21" in visible(trust_brief(quality, repo.metadata(), lang))


def test_zero_orders_is_distinct_from_itemless_order(repo):
    itemless = FilterState(date(2018, 8, 31), 1)
    empty = FilterState(date(2018, 8, 31), 1, customer_states=("RJ",))
    for state, advice in ((itemless, "1 order"), (empty, "No orders")):
        cur, prev = repo.current_and_previous_kpis(state)
        assert advice in visible(command_brief(state, cur, prev, "en"))
        assert advice in visible(revenue_brief(state, cur, repo.breakdown(state, "category"), "en"))
    assert revenue_bridge({"orders":1,"revenue":0},{"orders":0,"revenue":0}) is None


def test_partial_m1_never_reported_as_a_completed_repeat_period(repo):
    state = FilterState(date(2018, 8, 15))
    story = visible(retention_brief(state, repo.kpis(state), repo.cohort_matrix(state.as_of), "en"))
    assert "Jun 2018" in story and "Jul 2018" in story and "Aug 2018" not in story
    assert "0.42%" in story
    empty = visible(retention_brief(state, {"active_customers":0,"repeat_share":0}, pd.DataFrame(), "en"))
    assert "No active customers" in empty and "No complete" in empty


def test_no_report_does_not_pass_and_failed_tests_do_not_pass(repo):
    metadata = repo.metadata()
    assert "No verification report" in visible(trust_brief({}, metadata, "en"))
    failed = visible(trust_brief({"status":"failed","checks":{"a":True,"b":False}}, metadata, "en"))
    assert "1/2" in failed and "failed" in failed.lower()


def test_real_customer_stories_distinguish_one_order_and_two_orders_on_the_same_day(repo):
    from app.decision_briefs import customer_readout
    state = FilterState(date(2018, 8, 31))
    rows = repo.customer_table(state, limit=2)
    first, second = (rows.iloc[i] for i in range(2))
    first_text = visible(customer_readout(repo.customer_orders(first["customer_key"], state.as_of), "pt"))
    second_text = visible(customer_readout(repo.customer_orders(second["customer_key"], state.as_of), "en"))
    assert "R$ 13.440" in first_text and "uma única compra" in first_text
    assert "2 orders" in second_text and "same calendar day" in second_text and "65.0%" in second_text


def with_class(node, name):
    if isinstance(node, (tuple, list)):
        return [entry for child in node for entry in with_class(child, name)]
    if name in str(getattr(node, "className", "")).split():
        return [node]
    return with_class(node.children, name) if hasattr(node, "children") else []


def node_cards(node):
    return [tuple(visible(with_class(card, part)[0]) for part in ("kpi-label", "kpi-value", "kpi-context"))
            for card in with_class(node, "kpi-card")]


def test_denominators_are_for_the_filtered_orders_not_the_whole_snapshot(repo):
    close = repo.kpis(FilterState(date(2018, 8, 31)))
    assert (close["delivery_evaluable"], close["reviews_evaluable"]) == (6045, 6177)
    assert close["on_time_rate"] == pytest.approx(5681 / 6045)
    one = repo.kpis(FilterState(date(2018, 8, 31), 1))
    assert (one["orders"], one["delivery_evaluable"], one["reviews_evaluable"]) == (1, 0, 1)


def test_card_dashes_do_not_erase_measured_zeros_or_imply_a_delta(repo):
    from app.callbacks import _cards, _revenue_page, _retention_page
    one = FilterState(date(2018,8,31),1)
    empty = FilterState(date(2018,8,31),1,customer_states=("RJ",))
    for state, expected in ((one, {"Ticket médio": "R$ 0", "Entrega no prazo": "—", "Clientes recorrentes": "0,0%"}),
                            (empty, {"Ticket médio": "—", "Entrega no prazo": "—", "Clientes recorrentes": "—"})):
        cur, prev = repo.current_and_previous_kpis(state)
        cards = {label.strip(): (value, context) for label,value,context in node_cards(_cards(cur,prev))}
        for label, value in expected.items():
            assert cards[label][0] == value
            if value == "—":
                assert "Sem " in cards[label][1] and "%" not in cards[label][1]
        revenue = {k.strip():v for k,v,_ in node_cards(_revenue_page(repo,state))}
        assert revenue["Ticket médio"] == expected["Ticket médio"]
        assert revenue["Cancelamentos"] == ("100,0%" if state==one else "—")
    late = FilterState(date(2018,8,22),1,customer_states=("MA",))
    cur, prev = repo.current_and_previous_kpis(late)
    assert cur["delivery_evaluable"] == 1
    cards = {k.strip():v for k,v,_ in node_cards(_cards(cur,prev))}
    assert cards["Entrega no prazo"] == "0,0%"
    no_review = FilterState(date(2018,7,19),1,customer_states=("RN",))
    cards = {k.strip():v for k,v,_ in node_cards(_retention_page(repo,no_review))}
    assert cards["Avaliação média"] == "—"
    # RO has one dated on-time delivery on Aug 14, but the prior day has
    # an order with no evaluable delivery. Do not invent an improvement.
    actual, before = repo.current_and_previous_kpis(FilterState(date(2018,8,14),1,customer_states=("RO",)))
    assert (actual["delivery_evaluable"], before["orders"], before["delivery_evaluable"]) == (1,1,0)
    cards = {k:(v,descr) for k,v,descr in node_cards(_cards(actual,before,"en"))}
    assert cards["On-time delivery"] == ("100.0%", "No basis in previous window")
