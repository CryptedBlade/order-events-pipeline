# Guide: how this project works, step by step

No background needed. Read it with the files open next to you.

## 1. The problem

A grocery app sends a small message, called an **event**, each time an order moves forward:

placed → shopper_assigned → picked → delivered (or canceled)

Once a day all the events are saved in one file. We want two simple tables: one line per order, and one line per day.

It sounds like counting, but the files have three traps:

1. **Duplicates.** The same event is sometimes sent twice.
2. **Late events.** Some events from 1 October only show up in the 2 or 3 October file.
3. **A new column.** The third file has `app_version`, which the first two don't.

## 2. A few words to know

- **Database:** a place to keep tables. Here it is one file, `orders.db`, made by SQLite, which comes with Python.
- **SQL:** the language for asking questions of tables.
- **Primary key:** a column that can't repeat. If `event_id` is the primary key, the same event can't be stored twice.
- **Staging:** a cleaned copy of the raw data that the final tables are built from.
- **Transaction:** a group of steps that all happen or none do.
- **Idempotent:** doing it twice gives the same result as doing it once.

## 3. What happens when you type `python run.py`

`run.py` finds the files, opens the database and runs the SQL files in order. The thinking is in the SQL.

### Step 1: make the tables (`sql/01_tables.sql`)

`raw_events` keeps every row exactly as it came, so you can always look back at what was received.

`typed_events` is a **view**, a saved query. It turns text into numbers and dates, and writes a reason next to any row it can't use, such as "bad event_time".

### Step 2: keep each event once (`sql/02_staging.sql`)

This line does the work:

```sql
ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY source_file, row_num) AS copy_no
```

Read it as: put the rows with the same `event_id` in a pile, sort the pile with the earliest file first, and number them 1, 2, 3. Then keep only number 1.

The 1 October file has 752 rows but only 741 different events. The other 11 are repeats.

The step also writes down which orders this file touches, so that only those are worked out again.

### Step 3: one row per order (`sql/03_fact_orders.sql`)

Each order has several events on separate rows. This pattern pulls one of them out into its own column:

```sql
MIN(CASE WHEN event_type = 'placed' THEN event_time END) AS placed_at
```

It means: look only at the "placed" row and take its time.

Then the status: delivered if there is a delivered event, canceled if there is a canceled event, otherwise in_progress.

Minutes to deliver is the delivered time minus the placed time. SQLite gives seconds. Dividing by 6 gives tenths of a minute, so rounding that and dividing by 10 gives one decimal place.

### Step 4: one row per day (`sql/04_daily_metrics.sql`)

Count the orders of each day and average their minutes. Only the days that changed are done again.

## 4. A late event, followed all the way

Order 40104 was placed at 23:01:11 on 1 October and delivered at 00:12:11, just after midnight. That delivered event, number 900404, only arrived in the **3 October** file.

- After files 1 and 2, the order is `in_progress`, and 1 October shows 195 delivered.
- File 3 brings the missing event. The order becomes `delivered` in 71.0 minutes, and 1 October goes up to 196.

The order counts on 1 October, the day it was placed. It doesn't move to 2 October, when it was delivered, or 3 October, when the event reached us.

You can watch it happen: run `python run.py --reset` and compare the 1 October line after each file.

| After loading | Placed on 1 Oct | Delivered | Canceled |
|---|---|---|---|
| File 1 | 198 | 159 | 11 |
| File 2 | 208 | 195 | 12 |
| File 3 | 208 | 196 | 12 |

## 5. How we know it is right

- **Data checks** (`checks/`): each file is a query that hunts for bad rows. If it finds none, it passes.
- **Row count:** every row must be explained. 2,449 received = 2,396 kept + 53 duplicates + 0 rejected.
- **Tests** (`tests/`): made-up events where the answer is known by hand.

## 6. Try it yourself

1. Run `python run.py` twice and check that the files in `output` don't change.
2. In a **copy** of the project, change one `delivered` in a file to `teleported` and run it. See which check fails.
3. Write a query for average delivery minutes per store. Join `fact_orders` to `stores` on `store_id`.
4. Explain out loud, without looking: why keep `raw_events`? Why use the event's time and not the file's date? What makes a second load safe?

You can open `orders.db` with [DB Browser for SQLite](https://sqlitebrowser.org) to look at the tables and run queries.
