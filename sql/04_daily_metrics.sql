-- Only the days that changed are worked out again. This is how a late event
-- in the 3 October file corrects the 2 October numbers.
DELETE FROM daily_order_metrics
WHERE order_date IN (SELECT order_date FROM touched_dates);

INSERT INTO daily_order_metrics
SELECT
    order_date,
    COUNT(*),
    SUM(final_status = 'delivered'),
    SUM(final_status = 'canceled'),
    ROUND(AVG((STRFTIME('%s', delivered_at) - STRFTIME('%s', placed_at)) / 60.0), 1)
FROM fact_orders
WHERE order_date IN (SELECT order_date FROM touched_dates)
GROUP BY order_date;
