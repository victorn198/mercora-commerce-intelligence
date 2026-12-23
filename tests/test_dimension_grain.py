from datetime import date

import duckdb
import pytest

from app.repository import AnalyticsRepository, FilterState


def test_multi_item_orders_do_not_reweight_delivery_or_reviews(tmp_path):
    path = tmp_path / "grain.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute(
            """
            create table mart_sales_lines as
            select * from (values
               ('a','c1','bebidas','P1','SP','RJ','delivered',date '2018-08-20', true,false,false,5,1,15,1),
               ('a','c1','bebidas','P1','SP','RJ','delivered',date '2018-08-20', true,false,false,5,1,10,1),
               ('b','c2','bebidas','P1','SP','RJ','delivered',date '2018-08-20', true,false,true,2,5,20,1),
               ('c','c1','livros', 'P2','MG','RJ','invoiced', date '2018-08-21',false,false,null,null,null,7,1)
            ) t(order_id,customer_key,category_pt,product_id,customer_state,seller_state,order_status,purchase_date,
                is_delivered,is_cancelled,is_on_time,delivery_days,review_score,item_revenue,freight_value)
            """
        )
        db.execute("alter table mart_sales_lines add column customer_city varchar default 'Santos'")
        db.execute("""
            create table mart_orders as
            select order_id, any_value(purchase_date) as purchase_date,
                   sum(item_revenue) as item_revenue, sum(freight_value) as freight_value
            from mart_sales_lines group by order_id
        """)
    repo = AnalyticsRepository(path)
    state = FilterState(date(2018, 8, 31))
    for frame, dimension in (
        (repo.breakdown(state, "category"), "bebidas"),
        (repo.breakdown(state, "customer_state"), "SP"),
        (repo.product_breakdown(state, "bebidas"), "Produto P1"),
    ):
        row = frame.set_index("dimension").loc[dimension]
        assert (row.revenue, row.orders, row.customers) == (45, 2, 2)
        assert row.review_score == pytest.approx(3)
        assert row.on_time_rate == pytest.approx(0.5)
    state_result = repo.breakdown(state, "seller_state").iloc[0]
    assert state_result.orders == 3
    assert state_result.review_score == 3  # unrated order does not add a zero
    assert state_result.on_time_rate == 0.5
