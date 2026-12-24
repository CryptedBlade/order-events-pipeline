-- two copies of an event_id say the same thing
SELECT event_id
FROM typed_events
WHERE problem IS NULL
GROUP BY event_id
HAVING COUNT(DISTINCT order_id || '|' || store_id || '|' || event_type || '|' || event_time) > 1;
