-- no order is both delivered and canceled
SELECT order_id
FROM stg_events
WHERE event_type IN ('delivered', 'canceled')
GROUP BY order_id
HAVING COUNT(DISTINCT event_type) > 1;
