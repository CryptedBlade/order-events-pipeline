-- an order has each step only once
SELECT order_id, event_type, COUNT(*) AS times
FROM stg_events
GROUP BY order_id, event_type
HAVING COUNT(*) > 1;
