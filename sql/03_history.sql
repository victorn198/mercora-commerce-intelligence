-- Purchase-history lens. Final order outcomes are retrospective; this dataset is not an event log.
-- One definition serves the immutable end-of-analysis marts and any earlier selected date.
create or replace macro customers_at(cutoff_date) as table
with eligible as (
    select o.customer_key, o.order_id, o.purchase_date, o.customer_order_number,
           o.item_revenue, o.review_score, o.is_on_time,
           m.purchased_at, m.customer_state, m.customer_city
    from mart_customer_orders o
    join mart_orders m using(order_id)
    where o.purchase_date <= cutoff_date
),
rollup as (
    select customer_key,
           min(purchase_date) as first_purchase_date,
           max(purchase_date) as last_purchase_date,
           count(*) as lifetime_orders,
           sum(item_revenue::decimal(18, 2))::double as lifetime_revenue,
           avg(review_score) as average_review,
           avg(is_on_time::int) as on_time_rate,
           max(purchase_date) filter(where customer_order_number = 2) as second_purchase_date,
           first(customer_state order by purchased_at desc, order_id desc) as customer_state,
           first(customer_city order by purchased_at desc, order_id desc) as customer_city
    from eligible
    group by customer_key
),
scored as (
    select *,
           date_diff('day', last_purchase_date, cutoff_date) as recency_days,
           date_diff('day', first_purchase_date, second_purchase_date) as days_to_second_purchase,
           least(5, 1 + floor(5 * percent_rank() over(order by last_purchase_date)))::int as r_score,
           least(5, lifetime_orders)::int as f_score,
           least(5, 1 + floor(5 * percent_rank() over(order by round(lifetime_revenue, 2))))::int as m_score
    from rollup
)
select customer_key, first_purchase_date, last_purchase_date, lifetime_orders, lifetime_revenue,
       average_review, on_time_rate, second_purchase_date, recency_days, days_to_second_purchase,
       r_score, f_score, m_score, customer_state, customer_city,
       case when r_score >= 4 and f_score >= 3 and m_score >= 4 then 'Campeões'
            when r_score >= 3 and f_score >= 2 then 'Leais'
            when r_score >= 4 and f_score = 1 then 'Novos'
            when r_score <= 2 and f_score >= 2 then 'Em risco'
            when r_score <= 2 and f_score = 1 then 'Hibernando'
            else 'Potenciais'
       end as rfm_segment
from scored;

create or replace macro cohorts_at(cutoff_date) as table
with eligible as (
    select customer_key, date_trunc('month', purchase_date)::date as activity_month
    from mart_customer_orders where purchase_date <= cutoff_date
),
first_month as (
    select customer_key, min(activity_month) as cohort_month
    from eligible group by customer_key
),
sizes as (
    select cohort_month, count(*) as cohort_customers from first_month group by cohort_month
),
activity as (
    select f.cohort_month, date_diff('month', f.cohort_month, e.activity_month) as month_number,
           count(distinct e.customer_key) as active_customers
    from eligible e join first_month f using(customer_key)
    group by 1, 2
)
select s.cohort_month, t.month_number, coalesce(a.active_customers, 0) as active_customers,
       s.cohort_customers, coalesce(a.active_customers, 0)::double / s.cohort_customers as retention_rate
from sizes s
cross join lateral range(0, date_diff('month', s.cohort_month, cutoff_date) + 1) t(month_number)
left join activity a using(cohort_month, month_number);
