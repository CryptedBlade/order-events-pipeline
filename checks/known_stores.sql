-- every store_id is in stores.csv
SELECT DISTINCT f.store_id
FROM fact_orders f
LEFT JOIN stores s ON s.store_id = f.store_id
WHERE s.store_id IS NULL;
