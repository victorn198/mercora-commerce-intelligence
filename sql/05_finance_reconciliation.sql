-- Read-only analytical projection, one row per source order, entire source period.
-- Values are integer centavos. Round EACH input, never a many-to-many join.
-- Input integrity (keys, parents, monetary scale) is checked by the caller.
WITH items AS (
    SELECT order_id,
           count(*) AS item_lines,
           sum(CAST(round(price * 100) AS BIGINT)) AS item_cents,
           sum(CAST(round(freight_value * 100) AS BIGINT)) AS freight_cents
    FROM fact_order_items
    GROUP BY order_id
), payments AS (
    SELECT order_id,
           count(*) AS payment_lines,
           sum(CAST(round(payment_value * 100) AS BIGINT)) AS payment_cents
    FROM fact_payments
    GROUP BY order_id
), book AS (
    SELECT o.order_id,
           CAST(o.purchase_date AS VARCHAR) AS purchase_date,
           o.order_status,
           coalesce(i.item_lines, 0) AS item_lines,
           coalesce(p.payment_lines, 0) AS payment_lines,
           i.item_cents, i.freight_cents, p.payment_cents,
           coalesce(p.payment_cents, 0) - coalesce(i.item_cents, 0)
               - coalesce(i.freight_cents, 0) AS book_delta_cents
    FROM fact_orders o
    LEFT JOIN items i USING (order_id)
    LEFT JOIN payments p USING (order_id)
)
SELECT *,
       CASE WHEN item_lines > 0 AND payment_lines > 0
            THEN book_delta_cents END AS comparable_delta_cents,
       CASE WHEN item_lines = 0 AND payment_lines = 0 THEN 'no_both'
            WHEN item_lines = 0 THEN 'no_items'
            WHEN payment_lines = 0 THEN 'no_payments'
            WHEN book_delta_cents > 0 THEN 'positive'
            WHEN book_delta_cents < 0 THEN 'negative'
            ELSE 'match' END AS review_class
FROM book
ORDER BY order_id
