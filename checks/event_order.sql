-- events go placed, shopper_assigned, picked, delivered (or canceled after placed)
WITH t AS (
    SELECT
        order_id,
        MAX(CASE WHEN event_type = 'placed'           THEN event_time END) AS placed,
        MAX(CASE WHEN event_type = 'shopper_assigned' THEN event_time END) AS assigned,
        MAX(CASE WHEN event_type = 'picked'           THEN event_time END) AS picked,
        MAX(CASE WHEN event_type = 'delivered'        THEN event_time END) AS delivered,
        MAX(CASE WHEN event_type = 'canceled'         THEN event_time END) AS canceled
    FROM stg_events
    GROUP BY order_id
)
SELECT *
FROM t
WHERE placed > assigned OR placed > picked OR placed > delivered OR placed > canceled
   OR assigned > picked OR assigned > delivered
   OR picked > delivered;
