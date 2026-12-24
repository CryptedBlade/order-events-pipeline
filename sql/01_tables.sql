-- Every row of every file, exactly as it arrived. All text, nothing fixed yet.
CREATE TABLE IF NOT EXISTS raw_events (
    source_file TEXT NOT NULL,
    row_num     INTEGER NOT NULL,
    event_id    TEXT,
    order_id    TEXT,
    store_id    TEXT,
    event_type  TEXT,
    event_time  TEXT,
    app_version TEXT,
    PRIMARY KEY (source_file, row_num)
);

-- Same rows with proper types, plus a reason if the row can't be used.
CREATE VIEW IF NOT EXISTS typed_events AS
SELECT
    source_file,
    row_num,
    CAST(event_id AS INTEGER)            AS event_id,
    CAST(order_id AS INTEGER)            AS order_id,
    CAST(store_id AS INTEGER)            AS store_id,
    LOWER(TRIM(event_type))              AS event_type,
    DATETIME(TRIM(event_time))           AS event_time,
    NULLIF(TRIM(app_version), '')        AS app_version,
    CASE
        WHEN TRIM(COALESCE(event_id, '')) = '' OR TRIM(event_id) GLOB '*[^0-9]*' THEN 'bad event_id'
        WHEN TRIM(COALESCE(order_id, '')) = '' OR TRIM(order_id) GLOB '*[^0-9]*' THEN 'bad order_id'
        WHEN TRIM(COALESCE(store_id, '')) = '' OR TRIM(store_id) GLOB '*[^0-9]*' THEN 'bad store_id'
        WHEN LOWER(TRIM(COALESCE(event_type, ''))) NOT IN
             ('placed', 'shopper_assigned', 'picked', 'delivered', 'canceled') THEN 'unknown event_type'
        WHEN DATETIME(TRIM(event_time)) IS NULL THEN 'bad event_time'
    END AS problem
FROM raw_events;

-- Staging: each event once. The primary key makes a second copy impossible.
CREATE TABLE IF NOT EXISTS stg_events (
    event_id    INTEGER PRIMARY KEY,
    order_id    INTEGER NOT NULL,
    store_id    INTEGER NOT NULL,
    event_type  TEXT NOT NULL,
    event_time  TEXT NOT NULL,
    app_version TEXT,
    source_file TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_stg_order ON stg_events (order_id);

CREATE TABLE IF NOT EXISTS stores (
    store_id   INTEGER PRIMARY KEY,
    store_name TEXT,
    city       TEXT
);

-- delivered_at is kept so the daily average can use exact times.
CREATE TABLE IF NOT EXISTS fact_orders (
    order_id           INTEGER PRIMARY KEY,
    store_id           INTEGER NOT NULL,
    order_date         TEXT,
    placed_at          TEXT,
    delivered_at       TEXT,
    final_status       TEXT NOT NULL,
    minutes_to_deliver REAL
);

CREATE TABLE IF NOT EXISTS daily_order_metrics (
    order_date             TEXT PRIMARY KEY,
    orders_placed          INTEGER NOT NULL,
    orders_delivered       INTEGER NOT NULL,
    orders_canceled        INTEGER NOT NULL,
    avg_minutes_to_deliver REAL
);

-- One line per file: how many rows came in and what happened to them.
CREATE VIEW IF NOT EXISTS load_summary AS
SELECT
    r.source_file,
    COUNT(*)                                           AS rows_received,
    (SELECT COUNT(*) FROM stg_events s
      WHERE s.source_file = r.source_file)             AS events_kept,
    SUM(r.problem IS NOT NULL)                         AS rows_rejected,
    SUM(r.problem IS NULL)
      - (SELECT COUNT(*) FROM stg_events s
          WHERE s.source_file = r.source_file)         AS duplicates_skipped,
    (SELECT COUNT(*) FROM stg_events s
      WHERE s.source_file = r.source_file
        AND DATE(s.event_time) <
            REPLACE(SUBSTR(s.source_file, 8, 10), '_', '-')) AS late_events
FROM typed_events r
GROUP BY r.source_file;
