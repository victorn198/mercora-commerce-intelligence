from datetime import date

import pytest

from app.repository import AnalyticsRepository, FilterState
from pipeline.config import Settings


@pytest.fixture(scope="module")
def repo():
    return AnalyticsRepository(Settings.load().duckdb_path)


@pytest.mark.parametrize(("day", "n", "canceled"), [(date(2018, 8, 31), 6201, 88), (date(2017, 5, 15), 3030, 44)])
def test_orders_and_comparison_include_all_purchases(repo, day, n, canceled):
    state = FilterState(day)
    current, previous = repo.current_and_previous_kpis(state)
    assert (current["orders"], current["cancellation_rate"]) == (n, pytest.approx(canceled / n))
    for result, start, end in ((current, state.start_date, day), (previous, state.previous_start, state.previous_end)):
        with repo._connect() as c:
            count, cancelled, customers = c.execute("""
                select count(*), sum(is_cancelled::int), count(distinct customer_key)
                from fact_orders where purchase_date between ? and ?
            """, [start, end]).fetchone()
        assert result["orders"] == count
        assert result["active_customers"] == customers
        assert result["cancellation_rate"] == pytest.approx(cancelled / count)
    trend = repo.trend(state)
    assert trend["orders"].sum() == n
    assert trend["revenue"].sum() == pytest.approx(current["revenue"])


def test_zero_item_voucher_order_still_appears_in_order_filters_and_payment_mix(repo):
    state = FilterState(date(2018, 8, 31), window_days=1, customer_states=("SP",),
                        statuses=("canceled",), payment_types=("voucher",))
    values = repo.kpis(state)
    assert (values["revenue"], values["orders"], values["active_customers"], values["cancellation_rate"]) == (0, 1, 1, 1)
    assert repo.trend(state)[["revenue", "orders"]].values.tolist() == [[0, 1]]
    mix = repo.payment_mix(state)
    assert mix.to_dict("records") == [{"dimension": "voucher", "value": pytest.approx(63.89)}]
    assert repo.breakdown(state, "category").empty
    for item_filter in ({"categories": ("cama_mesa_banho",)}, {"seller_states": ("SP",)}):
        item_state = FilterState(state.as_of, window_days=1, **item_filter)
        assert repo.kpis(item_state)["orders"] == 0
        assert repo.payment_mix(item_state).empty


def test_category_and_seller_include_only_matched_lines_for_revenue(repo):
    state = FilterState(date(2018, 8, 31), categories=("cama_mesa_banho",), seller_states=("SP",))
    with repo._connect() as c:
        n, revenue = c.execute("""
            select count(distinct o.order_id), sum(i.price)
            from fact_orders o join fact_order_items i using(order_id)
            where purchase_date between ? and ? and i.category_pt=? and i.seller_state=?
        """, [state.start_date, state.as_of, state.categories[0], state.seller_states[0]]).fetchone()
    assert n > 0
    values = repo.kpis(state)
    assert values["orders"] == n
    assert values["revenue"] == pytest.approx(revenue)
    assert values["average_ticket"] == pytest.approx(revenue / n)
