-- daily numbers add up to the orders table
WITH f AS (
    SELECT order_date,
           COUNT(*) AS placed,
           SUM(final_status = 'delivered') AS delivered,
           SUM(final_status = 'canceled')  AS canceled
    FROM fact_orders
    WHERE order_date IS NOT NULL
    GROUP BY order_date
)
SELECT * FROM (
    SELECT * FROM f
    EXCEPT
    SELECT order_date, orders_placed, orders_delivered, orders_canceled FROM daily_order_metrics
)
UNION ALL
SELECT * FROM (
    SELECT order_date, orders_placed, orders_delivered, orders_canceled FROM daily_order_metrics
    EXCEPT
    SELECT * FROM f
);
