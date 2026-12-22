create or replace table mart_orders as
with item_totals as (
    select
        order_id,
        sum(price) as item_revenue,
        sum(freight_value) as freight_value,
        count(*) as item_lines,
        count(distinct product_id) as distinct_products,
        count(distinct seller_id) as distinct_sellers
    from fact_order_items
    group by order_id
),
payment_totals as (
    select
        order_id,
        sum(payment_value) as payment_value,
        max(payment_installments) as max_installments,
        string_agg(distinct payment_type, ', ' order by payment_type) as payment_types
    from fact_payments
    group by order_id
)
select
    o.*,
    coalesce(i.item_revenue, 0) as item_revenue,
    coalesce(i.freight_value, 0) as freight_value,
    coalesce(i.item_lines, 0) as item_lines,
    coalesce(i.distinct_products, 0) as distinct_products,
    coalesce(i.distinct_sellers, 0) as distinct_sellers,
    coalesce(p.payment_value, 0) as payment_value,
    p.max_installments,
    p.payment_types,
    r.review_score,
    r.review_count
from fact_orders o
left join item_totals i using(order_id)
left join payment_totals p using(order_id)
left join fact_reviews r using(order_id);

create or replace table mart_sales_lines as
select
    o.order_id,
    i.order_item_id,
    o.customer_key,
    o.customer_state,
    o.customer_city,
    o.order_status,
    o.purchase_date,
    o.purchased_at,
    o.is_delivered,
    o.is_cancelled,
    o.is_on_time,
    o.delivery_days,
    i.product_id,
    i.seller_id,
    i.category_pt,
    i.category_en,
    i.seller_state,
    i.seller_city,
    i.price as item_revenue,
    i.freight_value,
    r.review_score
from fact_order_items i
join fact_orders o using(order_id)
left join fact_reviews r using(order_id);

create or replace table mart_customer_orders as
select
    customer_key,
    order_id,
    purchase_date,
    item_revenue,
    freight_value,
    review_score,
    is_on_time,
    row_number() over(partition by customer_key order by purchased_at, order_id) as customer_order_number
from mart_orders
where not is_cancelled and purchase_date <= date '2018-08-31';
