# 🛒 Order Events Pipeline

### A SQL pipeline that turns messy daily files into order numbers you can trust

![SQL](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Data checks](https://img.shields.io/badge/Data%20checks-12-0A9EDC)
![Tests](https://img.shields.io/badge/Tests-10-217346)
![Data](https://img.shields.io/badge/Data-Practice%20lab-4ECDC4)

Count the orders in three daily files and you get 201, 219 and 214. All three numbers are wrong. Some rows were sent twice, and some turned up a day or two late.

This project loads the files one day at a time, sorts that out, and goes back to correct earlier days when late rows arrive.

**It's a practice project.** The brief and the data come from the [Incremental Order Events Pipeline](https://www.datacareerschool.com/datalabs/order-events-pipeline) lab by Data Career School. The lab is set at Instacart, but the data is invented and has nothing to do with the real company.

---

## 📊 At a Glance

| Order date | Placed | Delivered | Canceled | Avg minutes to deliver |
|---|---:|---:|---:|---:|
| 1 October 2025 | 208 | 196 | 12 | 68.1 |
| 2 October 2025 | 213 | 202 | 11 | 65.5 |
| 3 October 2025 | 204 | 174 | 13 | 67.4 |

That's 625 orders. The 17 missing from the delivered and canceled columns were still on their way when the last file ended.

---

## 📑 Table of Contents

1. [The Problem](#-the-problem)
2. [Key Findings](#-key-findings)
3. [How It Works](#-how-it-works)
4. [The Tables](#-the-tables)
5. [Data Problems and Fixes](#-data-problems-and-fixes)
6. [Why Loading Twice Is Safe](#-why-loading-twice-is-safe)
7. [Checks and Tests](#-checks-and-tests)
8. [How to Run It](#-how-to-run-it)
9. [Repository Structure](#-repository-structure)
10. [Limitations](#-limitations)
11. [Next Steps](#-next-steps)
12. [Author](#-author)

---

## 🎯 The Problem

A grocery app sends a small message, called an event, each time an order moves forward: placed, shopper assigned, picked, then delivered. Some orders end in canceled instead. All of a day's events land in one file.

Counting them sounds easy, but people looking at the same files kept getting different answers. The job is to build one table of orders and one table of daily numbers that come out the same every time.

---

## 🔍 Key Findings

1. **The first answer for a day isn't the final one.** After the first file, 1 October showed 198 orders. The second file added 10 that were placed that day but arrived late.
2. **One late row can change an old day.** Order 40104 was placed at 23:01 on 1 October and delivered at 00:12. That delivery only showed up in the 3 October file, and it took 1 October from 195 delivered to 196.
3. **About 2 rows in every 100 were repeats.** 53 of 2,449. Most were in the same file, but 15 came back in a later one, so cleaning each file separately would miss them.
4. **Every row is accounted for.** 2,449 received = 2,396 kept + 53 repeats + 0 rejected.

---

## 🧭 How It Works

```mermaid
flowchart TD
    A["Daily CSV file"] --> B["raw_events<br/>exact copy of the file"]
    B --> C["stg_events<br/>each event once"]
    C --> D["fact_orders<br/>one row per order"]
    D --> E["daily_order_metrics<br/>one row per day"]
    E --> F["12 data checks<br/>and CSV output"]
```

Python reads the file and starts each step. The actual work is done by four SQL files:

| File | What it does | SQL used |
|---|---|---|
| `01_tables.sql` | Creates the tables, spots unusable rows | `PRIMARY KEY`, views, `CASE` |
| `02_staging.sql` | Keeps each event once | `ROW_NUMBER() OVER`, temp tables |
| `03_fact_orders.sql` | Turns events into orders | CTE, `MIN(CASE ...)`, date arithmetic |
| `04_daily_metrics.sql` | Adds up each day | `GROUP BY`, `AVG` |

---

## 🧱 The Tables

| Table | One row per | What it's for |
|---|---|---|
| `raw_events` | Row in a file | What arrived, untouched, so you can always look back |
| `stg_events` | Event | Clean events with proper types |
| `fact_orders` | Order | Store, order date, final status, minutes to deliver |
| `daily_order_metrics` | Day | Placed, delivered, canceled and average minutes |

An order always counts on the day it was **placed**. If it's placed at 23:50 and delivered after midnight, the delivery still belongs to the first day.

---

## 🧹 Data Problems and Fixes

| Problem | How much | Fix |
|---|---:|---|
| Same event twice in one file | 38 rows | `event_id` is the primary key, so only one copy gets in |
| Same event again in a later file | 15 rows | The copy from the earliest file is kept |
| Event arrives in a later file | 67 events | The day comes from the event's own time, and the affected orders and days are worked out again |
| New `app_version` column in the third file | 1 file | Left empty for the older files |

The repeats all agreed with each other. The original columns had no missing values, no broken times and no unknown stores.

One side effect: if a repeat brings an app version that the first copy didn't have, the clean table won't show it. It's still in `raw_events`.

---

## 🔁 Why Loading Twice Is Safe

Loading a file again replaces its old rows instead of adding to them. Then only the events, orders and days it touches are rebuilt, so the result comes out the same.

Each load is also all or nothing. If something breaks half way, the database goes back to how it was.

---

## ✅ Checks and Tests

**12 data checks** run after every load. Each one is a short SQL query that looks for bad rows, such as an order that appears twice, a delivery before the order was placed, or daily numbers that don't add up to the orders table. No rows back means it passed.

**10 tests** run the pipeline on a handful of made-up events where the right answer is already known. They cover loading a file twice, loading files in the wrong order, and a load that fails half way.

---

## 💻 How to Run It

You only need [Python](https://www.python.org/downloads/) 3.8 or newer. SQLite comes with it, and there's nothing else to install.

```bat
git clone https://github.com/CryptedBlade/order-events-pipeline.git
cd order-events-pipeline
python run.py
```

No Git? Click Code, then Download ZIP, and open Command Prompt in the unzipped folder.

It prints the daily numbers after each file, so you can watch 1 October change as the late rows come in.

| Command | What it does |
|---|---|
| `python run.py` | Loads every file, runs the checks, writes the CSV files |
| `python run.py data/raw/events_2025_10_03.csv` | Loads one file |
| `python run.py --reset` | Starts again from an empty database |
| `python -m unittest discover tests` | Runs the tests |

---

## 📁 Repository Structure

```
order-events-pipeline/
├── data/raw/          # Three daily event files and the store list
├── sql/               # The four steps, in order
├── checks/            # 12 queries that look for bad rows
├── tests/             # Tests on made-up events
├── output/            # Orders, daily numbers and a row count per file
├── run.py             # Runs everything
├── GUIDE.md           # Each step explained from zero
└── README.md
```

New to this? Start with [GUIDE.md](GUIDE.md).

---

## 🚧 Limitations

- **It's small.** Three files and about 2,400 events. A real company would have millions and a bigger database than SQLite.
- **You start it by hand.** Nothing runs it when a new file arrives.
- **The data is tidier than real life.** The repeats never disagree with each other. If they did, a check would flag it, but a person would have to decide which copy is right.

---

## 🚀 Next Steps

- Compare delivery times by store and city.
- Flag orders that have been in progress for too long.
- Run the tests on every push with GitHub Actions.

---

## 👤 Author

**Harshvardhan Singh**
B.Tech, Electronics & Computer Engineering

[GitHub](https://github.com/CryptedBlade) · [LinkedIn](https://linkedin.com/in/harshhhhhh) · [Portfolio](https://harshhhhhdata.lovable.app)

Brief and data: [Data Career School](https://www.datacareerschool.com/datalabs/order-events-pipeline)
