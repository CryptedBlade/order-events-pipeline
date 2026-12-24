-- each good event_id in the files is in staging, and nothing extra is
SELECT event_id FROM typed_events WHERE problem IS NULL
EXCEPT
SELECT event_id FROM stg_events
UNION ALL
SELECT * FROM (
    SELECT event_id FROM stg_events
    EXCEPT
    SELECT event_id FROM typed_events WHERE problem IS NULL
);
