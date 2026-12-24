-- all events of an order carry the same store
SELECT order_id
FROM stg_events
GROUP BY order_id
HAVING COUNT(DISTINCT store_id) > 1;
