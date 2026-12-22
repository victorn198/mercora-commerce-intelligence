"""Purchase-history and calendar promises, independently reconciled against the source facts."""
from datetime import date

import pytest

from app.repository import AnalyticsRepository, FilterState
from pipeline.config import Settings


@pytest.fixture(scope="module")
def repository():
    return AnalyticsRepository(Settings.load().duckdb_path)


def test_midmonth_cohort_counts_only_observed_customers_and_months(repository):
    as_of = date(2017, 5, 15)
    result = repository.cohort_matrix(as_of, 36, 36)
    newest = result[result["cohort_month"].dt.date == date(2017, 5, 1)]
    assert newest[["month_number", "active_customers", "cohort_customers"]].values.tolist() == [[0, 1665, 1665]]
    assert (result["cohort_month"].dt.to_period("M").astype("int64") + result["month_number"]
            <= newest["cohort_month"].dt.to_period("M").astype("int64").iloc[0]).all()
    for _, frame in result.groupby("cohort_month"):
        assert frame["month_number"].tolist() == list(range(len(frame)))
    assert (result["active_customers"] == 0).any()
    assert (result["active_customers"] <= result["cohort_customers"]).all()
    assert (result["retention_rate"] == result["active_customers"] / result["cohort_customers"]).all()


def test_rfm_history_keeps_buyers_who_bought_again_after_cutoff(repository):
    cutoff = date(2017, 5, 15)
    state = FilterState(cutoff)
    with repository._connect() as c:
        total, revenue = c.execute("""
            select count(distinct f.customer_key), sum(i.price)
            from fact_orders f left join fact_order_items i using(order_id)
            where not f.is_cancelled and f.purchase_date <= ?
        """, [cutoff]).fetchone()
        key = c.execute("""
            select customer_key from fact_orders where not is_cancelled
            group by customer_key having min(purchase_date) <= ? and max(purchase_date) > ?
            order by customer_key limit 1
        """, [cutoff, cutoff]).fetchone()[0]
        n, last_date = c.execute("""
            select count(*), max(purchase_date) from fact_orders
            where not is_cancelled and customer_key = ? and purchase_date <= ?
        """, [key, cutoff]).fetchone()
    summary = repository.rfm_segments(state)
    assert summary["customers"].sum() == total == 9296
    assert summary["revenue"].sum() == pytest.approx(revenue)
    row = repository.customer_table(state, search=key).iloc[0]
    assert row["lifetime_orders"] == n
    assert row["recency_days"] == (cutoff - last_date).days
    detail = repository.customer_orders(key, cutoff)
    assert len(detail) == n
    assert max(detail["purchase_date"].dt.date) <= cutoff


def test_missing_and_after_boundary_views_are_safe(repository):
    before = date(2015, 1, 1)
    assert repository.cohort_matrix(before).empty
    assert repository.rfm_segments(FilterState(before)).empty
    assert repository.customer_table(FilterState(before)).empty
    assert repository.customer_orders("absent", before).empty
    assert repository.cohort_matrix(date(2020, 1, 1)).equals(repository.cohort_matrix(repository.analysis_end))


@pytest.mark.parametrize("threads", [1, 4])
def test_materialized_snapshot_and_historical_macros_agree(repository, threads):
    with repository._connect() as c:
        c.execute(f"set threads = {threads}")
        for entity in ("customers", "cohorts"):
            assert not c.execute(f"""
                with history as (select * from {entity}_at(?::date))
                select exists (
                    (select * from history except all select * from mart_{entity})
                    union all (select * from mart_{entity} except all select * from history)
                )
            """, [repository.analysis_end]).fetchone()[0]


def test_tied_scores_and_repeat_labels_are_honest(repository):
    with repository._connect() as c:
        for (value, score) in (("last_purchase_date", "r_score"), ("lifetime_orders", "f_score"),
                               ("round(lifetime_revenue, 2)", "m_score")):
            assert not c.execute(f"""
                select exists(select 1 from mart_customers group by {value}
                              having count(distinct {score}) != 1)
            """).fetchone()[0]
        assert c.execute("""
            select count(*) filter(where rfm_segment='Campeões'),
                   count(*) filter(where rfm_segment in ('Campeões', 'Leais') and lifetime_orders < 2)
            from mart_customers
        """).fetchone() == (118, 0)
    risk = repository.customer_table(FilterState(repository.analysis_end), limit=12,
                                     segments=("Em risco", "Hibernando"))
    assert len(risk) == 12
    assert set(risk["rfm_segment"]).issubset({"Em risco", "Hibernando"})


def test_same_day_delivery_counts_inclusive_of_whole_promise_day(repository):
    with repository._connect() as c:
        assert c.execute("""
            select count(*) filter(where is_on_time),
                   count(is_on_time),
                   count(*) filter(where is_on_time and delivered_at > estimated_delivery_at),
                   count(*) filter(where is_on_time is distinct from (delivered_at::date <= estimated_delivery_at::date))
            from fact_orders
        """).fetchone() == (89941, 96476, 1292, 0)
        for table in ("mart_orders", "mart_sales_lines", "mart_customer_orders"):
            assert c.execute(f"""
               select count(*) from {table} m join fact_orders f using(order_id)
               where m.is_on_time is distinct from f.is_on_time
            """).fetchone()[0] == 0
