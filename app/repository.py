from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property
from pathlib import Path
from typing import Iterable

import duckdb
import pandas as pd


@dataclass(frozen=True)
class FilterState:
    as_of: date
    window_days: int = 30
    categories: tuple[str, ...] = ()
    customer_states: tuple[str, ...] = ()
    seller_states: tuple[str, ...] = ()
    payment_types: tuple[str, ...] = ()
    statuses: tuple[str, ...] = ()

    @property
    def start_date(self) -> date:
        return self.as_of - timedelta(days=self.window_days - 1)

    @property
    def previous_end(self) -> date:
        return self.start_date - timedelta(days=1)

    @property
    def previous_start(self) -> date:
        return self.previous_end - timedelta(days=self.window_days - 1)


class AnalyticsRepository:
    def __init__(self, database_path: Path):
        self.database_path = database_path

    def _connect(self):
        return duckdb.connect(str(self.database_path), read_only=True)

    @staticmethod
    def _in_filter(column: str, values: Iterable[str], params: list) -> str:
        values = tuple(values)
        if not values:
            return ""
        params.extend(values)
        return f" and {column} in ({', '.join('?' for _ in values)})"

    def _cte(self, state: FilterState, start: date, end: date) -> tuple[str, list]:
        params: list = [start, end]
        orders = "o.purchase_date between ? and ?"
        orders += self._in_filter("o.customer_state", state.customer_states, params)
        orders += self._in_filter("o.order_status", state.statuses, params)
        if state.payment_types:
            payment = self._in_filter("p.payment_type", state.payment_types, params)
            orders += f" and exists (select 1 from fact_payments p where p.order_id = o.order_id {payment})"
        items = self._in_filter("l.category_pt", state.categories, params)
        items += self._in_filter("l.seller_state", state.seller_states, params)
        # Start with actual orders. Only an item-level filter requires an order to
        # have a matching line (and restricts its item revenue to those lines).
        if items:
            selected = """
                select o.*, i.revenue, i.freight from scoped_orders o
                join (select order_id, sum(item_revenue) as revenue, sum(freight_value) as freight
                      from selected_lines group by order_id) i using(order_id)
            """
        else:
            selected = "select o.*, o.item_revenue as revenue, o.freight_value as freight from scoped_orders o"
        return f"""
            with scoped_orders as (
                select o.* from mart_orders o where {orders}
            ), selected_lines as (
                select l.* from mart_sales_lines l
                semi join scoped_orders o using(order_id)
                where true {items}
            ), selected_orders as ({selected})
        """, params

    def metadata(self) -> dict:
        with self._connect() as connection:
            row = connection.execute("select * from build_metadata").fetchdf().iloc[0]
            return row.to_dict()

    def filter_options(self) -> dict[str, list[str]]:
        with self._connect() as connection:
            return {
                "categories": connection.execute(
                    "select distinct category_pt from fact_order_items where category_pt is not null order by 1"
                ).fetchnumpy()["category_pt"].tolist(),
                "customer_states": connection.execute(
                    "select distinct customer_state from fact_orders where customer_state is not null order by 1"
                ).fetchnumpy()["customer_state"].tolist(),
                "seller_states": connection.execute(
                    "select distinct seller_state from fact_order_items where seller_state is not null order by 1"
                ).fetchnumpy()["seller_state"].tolist(),
                "payment_types": connection.execute(
                    "select distinct payment_type from fact_payments where payment_type is not null order by 1"
                ).fetchnumpy()["payment_type"].tolist(),
                "statuses": connection.execute(
                    "select distinct order_status from fact_orders where order_status is not null order by 1"
                ).fetchnumpy()["order_status"].tolist(),
            }

    def category_translations(self) -> dict[str, str]:
        with self._connect() as connection:
            rows = connection.execute(
                "select distinct category_pt, category_en from dim_products where category_pt is not null and category_en is not null"
            ).fetchall()
        return {category_pt: category_en.replace("_", " ").title() for category_pt, category_en in rows}

    def kpis(self, state: FilterState, start: date | None = None, end: date | None = None) -> dict:
        start = start or state.start_date
        end = end or state.as_of
        cte, params = self._cte(state, start, end)
        params.extend([start, start])
        query = cte + """
        select
            coalesce(sum(o.revenue), 0) as revenue,
            count(*) as orders,
            count(distinct o.customer_key) as active_customers,
            count(o.is_on_time) as delivery_evaluable,
            count(o.review_score) as reviews_evaluable,
            count(*) filter (where o.is_on_time) as on_time_orders,
            count(*) filter (where o.is_cancelled) as cancelled_orders,
            count(distinct case when c.first_purchase_date < ? then o.customer_key end) as returning_customers,
            coalesce(sum(o.revenue) / nullif(count(*), 0), 0) as average_ticket,
            coalesce(
                count(distinct case when c.first_purchase_date < ? then o.customer_key end)::double
                / nullif(count(distinct o.customer_key), 0), 0
            ) as repeat_share,
            coalesce(avg(case when o.is_on_time then 1.0 when o.is_on_time is false then 0.0 end), 0) as on_time_rate,
            coalesce(avg(case when o.is_cancelled then 1.0 else 0.0 end), 0) as cancellation_rate,
            coalesce(avg(o.review_score), 0) as review_score
        from selected_orders o
        left join mart_customers c using(customer_key)
        """
        with self._connect() as connection:
            return connection.execute(query, params).fetchdf().iloc[0].to_dict()

    def current_and_previous_kpis(self, state: FilterState) -> tuple[dict, dict]:
        return (
            self.kpis(state),
            self.kpis(state, state.previous_start, state.previous_end),
        )

    def trend(self, state: FilterState) -> pd.DataFrame:
        cte, params = self._cte(state, state.start_date, state.as_of)
        query = cte + """
        select
            purchase_date,
            sum(revenue) as revenue,
            count(*) as orders,
            count(distinct customer_key) as customers
        from selected_orders
        group by purchase_date
        order by purchase_date
        """
        with self._connect() as connection:
            return connection.execute(query, params).fetchdf()

    def breakdown(self, state: FilterState, dimension: str, limit: int = 12) -> pd.DataFrame:
        allowed = {
            "category": "l.category_pt",
            "customer_state": "l.customer_state",
            "seller_state": "l.seller_state",
        }
        return self._order_grain_breakdown(state, allowed[dimension], limit)

    def _order_grain_breakdown(
        self, state: FilterState, column: str, limit: int, *, category: str | None = None
    ) -> pd.DataFrame:
        # A multi-item order contributes all of its revenue, but only one delivery
        # and one review to each dimension it actually touches.
        cte, params = self._cte(state, state.start_date, state.as_of)
        predicate = ""
        label = "dimension_key"
        if category is not None:
            predicate = "where l.category_pt = ?"
            params.append(category)
            label = "'Produto ' || substr(dimension_key, 1, 8)"
        params.append(limit)
        query = cte + f"""
        , dimension_orders as (
            select {column} as dimension_key, l.order_id,
                   any_value(l.customer_key) as customer_key,
                   sum(l.item_revenue) as item_revenue,
                   any_value(l.is_on_time) as is_on_time,
                   any_value(l.review_score) as review_score
            from selected_lines l
            {predicate}
            group by 1, 2
        )
        select {label} as dimension,
               sum(item_revenue) as revenue,
               count(*) as orders,
               count(distinct customer_key) as customers,
               avg(is_on_time::integer) as on_time_rate,
               avg(review_score) as review_score
        from dimension_orders
        group by dimension_key
        order by revenue desc, dimension_key
        limit ?
        """
        with self._connect() as connection:
            return connection.execute(query, params).fetchdf()

    def payment_mix(self, state: FilterState) -> pd.DataFrame:
        cte, params = self._cte(state, state.start_date, state.as_of)
        query = cte + """
        , order_scope as (select order_id from selected_orders)
        select p.payment_type as dimension, sum(p.payment_value) as value
        from fact_payments p
        join order_scope s using(order_id)
        group by p.payment_type
        order by value desc
        """
        with self._connect() as connection:
            return connection.execute(query, params).fetchdf()

    def product_breakdown(self, state: FilterState, category: str, limit: int = 12) -> pd.DataFrame:
        return self._order_grain_breakdown(state, "l.product_id", limit, category=category)

    def action_queue(self, state: FilterState) -> pd.DataFrame:
        category = self.breakdown(state, "category", limit=20)
        if category.empty:
            return category.assign(priority=pd.Series(dtype=float), signal=pd.Series(dtype=str))
        category = category.copy()
        category["priority"] = (
            category["revenue"].rank(pct=True, ascending=True) * 0.35
            + category["on_time_rate"].fillna(1).rank(pct=True, ascending=False) * 0.40
            + category["review_score"].fillna(5).rank(pct=True, ascending=False) * 0.25
        )
        category["signal"] = category.apply(
            lambda row: "Atraso" if row["on_time_rate"] < 0.85 else "Avaliação" if row["review_score"] < 4 else "Monitorar",
            axis=1,
        )
        return category.sort_values("priority", ascending=False).head(8)

    @cached_property
    def analysis_end(self) -> date:
        # One immutable dataset per app instance; no cache shared across different snapshots.
        with self._connect() as connection:
            return connection.execute("select analysis_end_date from build_metadata").fetchone()[0]

    def _history(self, entity: str, as_of: date) -> tuple[str, list]:
        # Names are code-owned; only cutoff values are supplied by the user.
        published, historical = {
            "customers": ("mart_customers", "customers_at"),
            "cohorts": ("mart_cohorts", "cohorts_at"),
        }[entity]
        if as_of >= self.analysis_end:
            return published, []
        return f"{historical}(?::date)", [as_of]

    def cohort_matrix(self, as_of: date, cohorts: int = 12, months: int = 6) -> pd.DataFrame:
        relation, params = self._history("cohorts", as_of)
        with self._connect() as connection:
            return connection.execute(
                f"""
                select cohort_month, month_number, active_customers, cohort_customers, retention_rate
                from {relation}
                where month_number between 0 and ?
                qualify dense_rank() over(order by cohort_month desc) <= ?
                order by cohort_month, month_number
                """,
                [*params, months, cohorts],
            ).fetchdf()

    def rfm_segments(self, state: FilterState) -> pd.DataFrame:
        relation, params = self._history("customers", state.as_of)
        with self._connect() as connection:
            return connection.execute(
                f"""
                select rfm_segment as dimension, count(*) as customers, sum(lifetime_revenue) as revenue
                from {relation}
                group by rfm_segment
                order by customers desc, dimension
                """, params,
            ).fetchdf()

    def customer_table(self, state: FilterState, search: str = "", limit: int = 100,
                       segments: tuple[str, ...] = ()) -> pd.DataFrame:
        relation, params = self._history("customers", state.as_of)
        search = search.strip().lower()
        params.extend([search, search])
        segment_filter = self._in_filter("rfm_segment", segments, params)
        with self._connect() as connection:
            return connection.execute(
                f"""
                select
                    customer_key, customer_state, customer_city, rfm_segment, lifetime_orders,
                    round(lifetime_revenue, 2) as lifetime_revenue, recency_days, days_to_second_purchase,
                    round(average_review, 2) as average_review
                from {relation}
                where (? = '' or contains(lower(customer_key), ?)) {segment_filter}
                order by lifetime_revenue desc, customer_key
                limit ?
                """, [*params, limit],
            ).fetchdf()

    def customer_orders(self, customer_key: str, as_of: date) -> pd.DataFrame:
        with self._connect() as connection:
            return connection.execute(
                """
                select purchase_date, order_id, item_revenue, freight_value, review_score, is_on_time
                from mart_customer_orders
                where customer_key = ? and purchase_date <= ?
                order by purchase_date desc, order_id
                """, [customer_key, as_of],
            ).fetchdf()

    def table_counts(self) -> pd.DataFrame:
        tables = [
            "fact_orders",
            "fact_order_items",
            "fact_payments",
            "fact_reviews",
            "mart_orders",
            "mart_sales_lines",
            "mart_customers",
            "mart_cohorts",
        ]
        with self._connect() as connection:
            return pd.DataFrame(
                [{"table": table, "rows": connection.execute(f"select count(*) from {table}").fetchone()[0]} for table in tables]
            )
