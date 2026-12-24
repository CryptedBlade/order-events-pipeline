"""Loads the daily order event files into orders.db, one file at a time.

python run.py                                   load every file in data/raw, oldest first
python run.py data/raw/events_2025_10_03.csv    load just this file
python run.py --reset                           delete orders.db and start again
"""
import csv
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "raw"
OUT = HERE / "output"
DB = HERE / "orders.db"

REQUIRED = ["event_id", "order_id", "store_id", "event_type", "event_time"]
COLUMNS = REQUIRED + ["app_version"]


def connect(path=DB):
    # isolation_level=None: load_file starts and ends its own transaction
    con = sqlite3.connect(path, isolation_level=None)
    run_sql(con, "01_tables.sql")
    return con


def run_sql(con, name):
    """Run a .sql file statement by statement (executescript would commit early)."""
    statement = ""
    for line in (HERE / "sql" / name).read_text(encoding="utf-8").splitlines(True):
        statement += line
        if sqlite3.complete_statement(statement):
            con.execute(statement)
            statement = ""


def read_events(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        missing = [c for c in REQUIRED if c not in header]
        if missing:
            raise ValueError(f"{path.name} is missing columns: {', '.join(missing)}")
        extra = [c for c in header if c not in COLUMNS]
        if extra:
            print(f"  note: columns not loaded: {', '.join(extra)}")
        # .get gives None when a file has no app_version column
        return [
            (path.name, i, *(row.get(c) for c in COLUMNS))
            for i, row in enumerate(reader, start=1)
        ]


def load_stores(con, path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [(r["store_id"], r["store_name"], r["city"]) for r in csv.DictReader(f)]
    con.executemany("INSERT OR REPLACE INTO stores VALUES (?, ?, ?)", rows)


def load_file(con, path):
    path = Path(path)
    if not re.fullmatch(r"events_\d{4}_\d{2}_\d{2}\.csv", path.name):
        raise ValueError(f"{path.name}: expected a name like events_2025_10_01.csv")
    rows = read_events(path)

    # All or nothing: if any step fails, the database goes back to how it was.
    con.execute("BEGIN")
    try:
        con.execute(
            "CREATE TEMP TABLE incoming (source_file, row_num, event_id, order_id, "
            "store_id, event_type, event_time, app_version)"
        )
        con.executemany("INSERT INTO incoming VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
        run_sql(con, "02_staging.sql")
        run_sql(con, "03_fact_orders.sql")
        run_sql(con, "04_daily_metrics.sql")
        for t in ("incoming", "touched_events", "touched_orders", "touched_dates"):
            con.execute(f"DROP TABLE temp.{t}")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def run_checks(con):
    """Each file in checks/ is a query that returns the bad rows. No rows = pass."""
    failed = {}
    for path in sorted((HERE / "checks").glob("*.sql")):
        bad = con.execute(path.read_text(encoding="utf-8")).fetchall()
        if bad:
            failed[path.stem] = bad
    return failed


def export(con, folder=OUT):
    folder.mkdir(exist_ok=True)
    queries = {
        "fact_orders.csv": "SELECT order_id, store_id, order_date, placed_at, final_status, "
                           "minutes_to_deliver FROM fact_orders ORDER BY order_id",
        "daily_order_metrics.csv": "SELECT * FROM daily_order_metrics ORDER BY order_date",
        "load_summary.csv": "SELECT * FROM load_summary ORDER BY source_file",
    }
    for name, query in queries.items():
        cur = con.execute(query)
        with open(folder / name, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow([c[0] for c in cur.description])
            writer.writerows(cur)


def show(con, query):
    cur = con.execute(query)
    table = [[c[0] for c in cur.description]]
    table += [["" if v is None else str(v) for v in row] for row in cur]
    widths = [max(len(r[i]) for r in table) for i in range(len(table[0]))]
    for row in table:
        print("  " + "  ".join(v.ljust(w) for v, w in zip(row, widths)).rstrip())


def main(args):
    if "--reset" in args:
        DB.unlink(missing_ok=True)
        args = [a for a in args if a != "--reset"]

    files = [Path(a) for a in args] or sorted(RAW.glob("events_*.csv"))
    if not files:
        sys.exit("No event files found in data/raw. See the README for the download link.")

    con = connect()
    if (RAW / "stores.csv").exists():
        load_stores(con, RAW / "stores.csv")

    for path in files:
        print(f"\nLoading {path.name}")
        load_file(con, path)
        show(con, "SELECT * FROM daily_order_metrics ORDER BY order_date")

    print("\nWhat happened to the rows")
    show(con, "SELECT * FROM load_summary ORDER BY source_file")
    export(con)

    failed = run_checks(con)
    total = len(list((HERE / "checks").glob("*.sql")))
    print(f"\nData checks: {total - len(failed)} of {total} passed")
    for name, bad in failed.items():
        print(f"  FAILED {name}: {len(bad)} rows, for example {bad[:3]}")
    con.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
