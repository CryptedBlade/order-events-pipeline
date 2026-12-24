"""Tests on a few made-up events, where the right answer is known in advance.

Run from the project folder: python -m unittest discover tests
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run

OLD = ["event_id", "order_id", "store_id", "event_type", "event_time"]
NEW = OLD + ["app_version"]

DAY1 = [
    (1, 10, 101, "placed", "2025-10-01T09:00:00Z"),
    (2, 10, 101, "shopper_assigned", "2025-10-01T09:05:00Z"),
    (3, 10, 101, "picked", "2025-10-01T09:30:00Z"),
    (4, 10, 101, "delivered", "2025-10-01T10:00:00Z"),
    (4, 10, 101, "delivered", "2025-10-01T10:00:00Z"),   # sent twice
    (5, 11, 102, "placed", "2025-10-01T23:50:00Z"),
]
DAY2 = [
    (1, 10, 101, "placed", "2025-10-01T09:00:00Z"),      # repeat from day 1
    (6, 11, 102, "delivered", "2025-10-02T00:20:00Z"),   # order from day 1, past midnight
    (7, 12, 101, "placed", "2025-10-02T08:00:00Z"),
    (8, 12, 101, "canceled", "2025-10-02T08:10:00Z"),
    (9, 13, 101, "placed", "2025-10-02T09:00:00Z"),
]
DAY3 = [
    (10, 14, 102, "placed", "2025-10-01T12:00:00Z", "5.12.1"),     # two days late
    (11, 13, 101, "delivered", "2025-10-02T09:45:15Z", "5.13.0"),  # one day late
]


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.con = run.connect(":memory:")
        self.con.executemany("INSERT INTO stores VALUES (?, ?, ?)",
                             [(101, "A", "X"), (102, "B", "Y")])

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def load(self, day, rows, header=None):
        path = self.folder / f"events_2025_10_0{day}.csv"
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header or (NEW if day == 3 else OLD))
            writer.writerows(rows)
        run.load_file(self.con, path)

    def load_all(self):
        self.load(1, DAY1)
        self.load(2, DAY2)
        self.load(3, DAY3)

    def table(self, name):
        return self.con.execute(f"SELECT * FROM {name} ORDER BY 1, 2").fetchall()

    def tables(self):
        return [self.table(t) for t in
                ("raw_events", "stg_events", "fact_orders", "daily_order_metrics")]

    def test_final_numbers(self):
        self.load_all()
        self.assertEqual(self.table("daily_order_metrics"), [
            ("2025-10-01", 3, 2, 0, 45.0),   # 60 and 30 minutes
            ("2025-10-02", 2, 1, 1, 45.3),   # 45.25 minutes
        ])
        self.assertEqual(run.run_checks(self.con), {})

    def test_duplicates_kept_once(self):
        self.load_all()
        self.assertEqual(len(self.table("stg_events")), 11)
        self.assertEqual(
            self.con.execute("SELECT source_file FROM stg_events WHERE event_id = 1").fetchone()[0],
            "events_2025_10_01.csv")

    def test_late_events_update_the_old_day(self):
        self.load(1, DAY1)
        self.assertEqual(self.table("daily_order_metrics"), [("2025-10-01", 2, 1, 0, 60.0)])
        self.load(2, DAY2)
        self.assertEqual(self.table("daily_order_metrics")[0], ("2025-10-01", 2, 2, 0, 45.0))
        self.load(3, DAY3)
        self.assertEqual(self.table("daily_order_metrics")[0], ("2025-10-01", 3, 2, 0, 45.0))

    def test_loading_twice_changes_nothing(self):
        self.load_all()
        before = self.tables()
        self.load(2, DAY2)
        self.assertEqual(self.tables(), before)
        self.load_all()
        self.assertEqual(self.tables(), before)

    def test_file_order_does_not_matter(self):
        self.load_all()
        expected = self.tables()
        self.con.close()
        self.con = run.connect(":memory:")
        self.load(3, DAY3)
        self.load(1, DAY1)
        self.load(2, DAY2)
        self.assertEqual(self.tables(), expected)

    def test_new_column(self):
        self.load_all()
        versions = dict(self.con.execute("SELECT event_id, app_version FROM stg_events"))
        self.assertIsNone(versions[1])
        self.assertEqual(versions[10], "5.12.1")

    def test_corrected_file_replaces_the_old_one(self):
        self.load_all()
        self.load(2, [r for r in DAY2 if r[1] != 12])
        self.assertNotIn(12, [r[0] for r in self.table("fact_orders")])
        self.assertEqual(self.table("daily_order_metrics")[1], ("2025-10-02", 1, 1, 0, 45.3))

    def test_failed_load_leaves_no_trace(self):
        self.load(1, DAY1)
        before = self.tables()
        real = run.run_sql

        def broken(con, name):
            if name == "04_daily_metrics.sql":
                raise RuntimeError("stopped half way")
            real(con, name)

        run.run_sql = broken
        try:
            with self.assertRaises(RuntimeError):
                self.load(2, DAY2)
        finally:
            run.run_sql = real
        self.assertEqual(self.tables(), before)
        self.load(2, DAY2)   # and the next try works

    def test_missing_column_is_refused(self):
        with self.assertRaises(ValueError):
            self.load(1, [(1, 10)], header=["event_id", "order_id"])

    def test_checks_catch_bad_data(self):
        self.load(1, [
            (1, 10, 101, "placed", "2025-10-01T09:00:00Z"),
            (2, 10, 101, "delivered", "2025-10-01T08:00:00Z"),   # before it was placed
            (3, 10, 101, "canceled", "2025-10-01T09:30:00Z"),    # and canceled as well
            (4, 11, 999, "picked", "2025-10-01T09:00:00Z"),      # unknown store, never placed
            (5, 12, 101, "teleported", "2025-10-01T09:00:00Z"),
            (6, 13, 101, "placed", "yesterday"),
            (1, 10, 101, "placed", "2025-10-01T09:01:00Z"),      # same id, different time
        ])
        self.assertEqual(set(run.run_checks(self.con)), {
            "event_order", "one_ending", "known_stores", "has_placed_event",
            "no_rejected_rows", "duplicates_match"})
        self.assertEqual(len(run.run_checks(self.con)["no_rejected_rows"]), 2)


if __name__ == "__main__":
    unittest.main()
