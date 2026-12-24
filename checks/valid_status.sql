-- final_status is delivered, canceled or in_progress
SELECT order_id, final_status
FROM fact_orders
WHERE final_status NOT IN ('delivered', 'canceled', 'in_progress')
   OR final_status IS NULL;
