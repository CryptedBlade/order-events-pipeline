-- no row was unusable (bad id, type or time)
SELECT source_file, row_num, problem
FROM typed_events
WHERE problem IS NOT NULL;
