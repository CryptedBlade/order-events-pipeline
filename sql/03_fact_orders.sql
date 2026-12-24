-- Remember the days these orders were on before the change.
CREATE TEMP TABLE touched_dates AS
SELECT DISTINCT order_date
FROM fact_orders
WHERE order_id IN (SELECT order_id FROM touched_orders);

DELETE FROM fact_orders
WHERE order_id IN (SELECT order_id FROM touched_orders);

-- Work each order out again from all of its events.
WITH per_order AS (
    SELECT
        order_id,
        MIN(store_id)                                              AS store_id,
        MIN(CASE WHEN event_type = 'placed'    THEN event_time END) AS placed_at,
        MIN(CASE WHEN event_type = 'delivered' THEN event_time END) AS delivered_at,
        MAX(event_type = 'canceled')                               AS was_canceled
    FROM stg_events
    WHERE order_id IN (SELECT order_id FROM touched_orders)
    GROUP BY order_id
)
INSERT INTO fact_orders
SELECT
    order_id,
    store_id,
    DATE(placed_at),
    placed_at,
    delivered_at,
    CASE
        WHEN delivered_at IS NOT NULL THEN 'delivered'
        WHEN was_canceled             THEN 'canceled'
        ELSE 'in_progress'
    END,
    -- seconds / 6 is tenths of a minute, so this rounds to 1 decimal place
    ROUND((STRFTIME('%s', delivered_at) - STRFTIME('%s', placed_at)) / 6.0) / 10.0
FROM per_order;

INSERT INTO touched_dates
SELECT DISTINCT order_date
FROM fact_orders
WHERE order_id IN (SELECT order_id FROM touched_orders);
