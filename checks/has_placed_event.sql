-- every order has a placed event (without one it has no order_date)
SELECT order_id
FROM fact_orders
WHERE placed_at IS NULL;
