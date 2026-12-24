-- incoming holds the file being loaded (run.py fills it).
-- First note which events this load touches, including events from an older
-- copy of the same file, in case the file was corrected and sent again.
CREATE TEMP TABLE touched_events AS
SELECT CAST(event_id AS INTEGER) AS event_id
FROM raw_events
WHERE source_file IN (SELECT source_file FROM incoming)
UNION
SELECT CAST(event_id AS INTEGER) FROM incoming;

CREATE TEMP TABLE touched_orders AS
SELECT DISTINCT order_id
FROM stg_events
WHERE event_id IN (SELECT event_id FROM touched_events);

-- Replace this file's raw rows instead of adding to them.
DELETE FROM raw_events
WHERE source_file IN (SELECT source_file FROM incoming);

INSERT INTO raw_events
SELECT source_file, row_num, event_id, order_id, store_id, event_type, event_time, app_version
FROM incoming;

-- Rebuild the touched events. If an event_id shows up more than once,
-- keep the copy from the earliest file, then the earliest row.
DELETE FROM stg_events
WHERE event_id IN (SELECT event_id FROM touched_events);

INSERT INTO stg_events
SELECT event_id, order_id, store_id, event_type, event_time, app_version, source_file
FROM (
    SELECT t.*,
           ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY source_file, row_num) AS copy_no
    FROM typed_events t
    WHERE problem IS NULL
      AND event_id IN (SELECT event_id FROM touched_events)
)
WHERE copy_no = 1;

INSERT INTO touched_orders
SELECT DISTINCT order_id
FROM stg_events
WHERE event_id IN (SELECT event_id FROM touched_events);
