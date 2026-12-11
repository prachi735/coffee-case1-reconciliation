"""Unit and integration tests for Coffee Case 1 reconciliation."""
import csv
import hashlib
import json
import sqlite3
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import generate
import render_charts
import verify

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ANALYST_DIR = DATA_DIR / "analyst"
SQL_DIR = ROOT / "sql"


def load_csv_into_table(db: sqlite3.Connection, table: str, csv_path: Path) -> None:
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        assert fields is not None
        col_defs = ", ".join(f'"{name}"' for name in fields)
        placeholders = ", ".join("?" for _ in fields)
        db.execute(f"CREATE TABLE {table} ({col_defs})")
        db.executemany(
            f"INSERT INTO {table} VALUES ({placeholders})",
            ([row[name] for name in fields] for row in reader),
        )


def load_views(db: sqlite3.Connection) -> None:
    db.executescript((SQL_DIR / "order_classification.sql").read_text(encoding="utf-8"))


def make_empty_reconciliation_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute(
        'CREATE TABLE orders ("Id", "Created at", "Test", "Paid at", "Cancelled at", "Fulfilled at")'
    )
    db.execute('CREATE TABLE google ("Day", "Conversions", "Conversions (by conv. time)")')
    db.execute('CREATE TABLE impressions ("date_start", "action_type", "value")')
    db.execute('CREATE TABLE conversions ("date_start", "action_type", "value")')
    load_views(db)
    return db


class TestCoffeeCase1(unittest.TestCase):
    def test_committed_csv_hashes_match_manifest(self) -> None:
        manifest = json.loads((DATA_DIR / "verification.json").read_text(encoding="utf-8"))
        expected = manifest["identical_exports_sha256"]
        actual_files = {p.name for p in ANALYST_DIR.glob("*.csv")}
        self.assertEqual(actual_files, set(expected))
        for name, expected_sha in expected.items():
            actual_sha = hashlib.sha256((ANALYST_DIR / name).read_bytes()).hexdigest()
            self.assertEqual(actual_sha, expected_sha, f"SHA-256 mismatch for {name}")

    def test_reconciliation_sql_against_committed_csvs(self) -> None:
        db = sqlite3.connect(":memory:")
        load_csv_into_table(db, "orders", ANALYST_DIR / "shopify_orders.csv")
        load_csv_into_table(db, "google", ANALYST_DIR / "google_ads.csv")
        load_csv_into_table(db, "impressions", ANALYST_DIR / "meta_impression.csv")
        load_csv_into_table(db, "conversions", ANALYST_DIR / "meta_conversion.csv")
        load_views(db)
        sql = (SQL_DIR / "reconciliation.sql").read_text(encoding="utf-8")
        cur = db.execute(sql)
        cols = [desc[0] for desc in cur.description]
        row = cur.fetchone()
        db.close()

        self.assertEqual(
            cols,
            [
                "recorded_orders",
                "booked_orders",
                "raw_gap",
                "aligned_gap",
                "date_adjustment_x",
                "eligibility_adjustment_y",
                "overlap_lower",
                "overlap_upper",
            ],
        )
        self.assertEqual(row, (909, 790, 37, 107, -49, 119, 46, 331))
        recorded, booked, raw_gap, aligned_gap, x, y, lower, upper = row
        self.assertEqual(raw_gap + x + y, aligned_gap)
        self.assertEqual(recorded - booked, y)
        self.assertLessEqual(lower, upper)

    def test_memo_metrics_sql_against_committed_csvs(self) -> None:
        db = sqlite3.connect(":memory:")
        load_csv_into_table(db, "orders", ANALYST_DIR / "shopify_orders.csv")
        load_csv_into_table(db, "google", ANALYST_DIR / "google_ads.csv")
        load_csv_into_table(db, "impressions", ANALYST_DIR / "meta_impression.csv")
        load_csv_into_table(db, "conversions", ANALYST_DIR / "meta_conversion.csv")
        load_views(db)
        sql = (SQL_DIR / "memo_metrics.sql").read_text(encoding="utf-8")
        cur = db.execute(sql)
        cols = [desc[0] for desc in cur.description]
        metrics = dict(zip(cols, cur.fetchone()))
        db.close()

        expected = {
            "recorded_orders": 909,
            "booked_orders": 790,
            "excluded_test": 21,
            "excluded_unpaid": 29,
            "excluded_early_cancel": 69,
            "later_cancelled_booked": 24,
            "refunded_booked_orders": 69,
            "refunded_booked_usd": "1635.00",
            "gross_booked_usd": "20218.80",
            "google_as_reported": 595,
            "google_aligned": 564,
            "meta_as_reported": 351,
            "meta_aligned": 333,
            "raw_gap": 37,
            "date_adjustment_x": -49,
            "eligibility_adjustment_y": 119,
            "aligned_gap": 107,
            "overlap_lower": 46,
            "overlap_upper": 331,
            "paid_overlap_lower": 59,
        }
        self.assertEqual(metrics, expected)
        self.assertEqual(
            metrics["excluded_test"] + metrics["excluded_unpaid"] + metrics["excluded_early_cancel"],
            metrics["eligibility_adjustment_y"],
        )
        self.assertEqual(
            metrics["raw_gap"] + metrics["date_adjustment_x"] + metrics["eligibility_adjustment_y"],
            metrics["aligned_gap"],
        )

    def test_daily_metrics_sql_against_committed_csvs(self) -> None:
        db = sqlite3.connect(":memory:")
        load_csv_into_table(db, "orders", ANALYST_DIR / "shopify_orders.csv")
        load_csv_into_table(db, "google", ANALYST_DIR / "google_ads.csv")
        load_csv_into_table(db, "impressions", ANALYST_DIR / "meta_impression.csv")
        load_csv_into_table(db, "conversions", ANALYST_DIR / "meta_conversion.csv")
        load_views(db)
        sql = (SQL_DIR / "daily_metrics.sql").read_text(encoding="utf-8")
        cur = db.execute(sql)
        cols = [desc[0] for desc in cur.description]
        rows = [dict(zip(cols, row)) for row in cur.fetchall()]
        db.close()

        self.assertEqual(len(rows), 30)
        self.assertEqual(sum(r["recorded"] for r in rows), 909)
        self.assertEqual(sum(r["paid"] for r in rows), 880)
        self.assertEqual(sum(r["booked"] for r in rows), 790)
        self.assertEqual(sum(r["g"] for r in rows), 564)
        self.assertEqual(sum(r["m"] for r in rows), 333)
        self.assertEqual(sum(r["overlap_lower"] for r in rows), 46)
        self.assertEqual(sum(r["paid_overlap_lower"] for r in rows), 59)
        self.assertEqual(sum(r["overlap_upper"] for r in rows), 331)

        bf = next(r for r in rows if r["day"] == "2025-11-28")
        self.assertEqual(bf["recorded"], 64)
        self.assertEqual(bf["combined_claims"], 62)
        self.assertEqual((bf["overlap_lower"], bf["overlap_upper"]), (0, 18))

    def test_ga4_reconciliation_sql_against_committed_csvs(self) -> None:
        db = sqlite3.connect(":memory:")
        load_csv_into_table(db, "orders", ANALYST_DIR / "shopify_orders.csv")
        load_csv_into_table(db, "ga4", ANALYST_DIR / "ga4_purchase_events.csv")
        load_views(db)
        sql = (SQL_DIR / "ga4_reconciliation.sql").read_text(encoding="utf-8")
        cur = db.execute(sql)
        cols = [desc[0] for desc in cur.description]
        ga4 = dict(zip(cols, cur.fetchone()))
        db.close()

        expected = {
            "nov_recorded": 909,
            "nov_paid": 880,
            "nov_booked": 790,
            "nov_paid_excluded": 90,
            "ga4_nov_ny_events": 811,
            "ga4_nov_blank_id": 37,
            "ga4_matched_nov": 774,
            "ga4_matched_booked": 690,
            "ga4_matched_excluded": 84,
            "ga4_matched_test": 20,
            "ga4_matched_early_cancel": 64,
        }
        self.assertEqual(ga4, expected)
        self.assertEqual(ga4["ga4_nov_blank_id"] + ga4["ga4_matched_nov"], ga4["ga4_nov_ny_events"])
        self.assertEqual(ga4["ga4_matched_booked"] + ga4["ga4_matched_excluded"], ga4["ga4_matched_nov"])
        self.assertEqual(ga4["ga4_matched_test"] + ga4["ga4_matched_early_cancel"], ga4["ga4_matched_excluded"])

    def test_edge_case_duplicate_order_id_and_zero_activity_spine(self) -> None:
        db = make_empty_reconciliation_db()
        # Same order ID appears twice; only Nov 10 has activity (29 zero-activity days via spine).
        dup_row = ("O_DUP", "2025-11-10T19:00:00-05:00", "0", "2025-11-10T19:02:00-05:00", "", "2025-11-12T19:00:00-05:00")
        db.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", [dup_row, dup_row])
        db.execute("INSERT INTO google VALUES ('2025-11-10', '1', '1')")
        db.execute(
            "INSERT INTO impressions VALUES ('2025-11-10', 'offsite_conversion.fb_pixel_purchase', '1')"
        )
        db.execute(
            "INSERT INTO conversions VALUES ('2025-11-10', 'offsite_conversion.fb_pixel_purchase', '1')"
        )
        sql = (SQL_DIR / "reconciliation.sql").read_text(encoding="utf-8")
        row = db.execute(sql).fetchone()
        db.close()

        # 1 distinct recorded/booked order, 1 Google + 1 Meta claim => raw_gap=1, aligned_gap=1, lower=1, upper=1
        self.assertEqual(row, (1, 1, 1, 1, 0, 0, 1, 1))

    def test_edge_case_non_purchase_meta_action_type_filtered(self) -> None:
        db = make_empty_reconciliation_db()
        db.execute(
            "INSERT INTO orders VALUES ('O_1', '2025-11-15T18:00:00-05:00', '0', '2025-11-15T18:01:00-05:00', '', '')"
        )
        db.execute("INSERT INTO google VALUES ('2025-11-15', '1', '1')")
        db.executemany(
            "INSERT INTO impressions VALUES (?, ?, ?)",
            [
                ("2025-11-15", "offsite_conversion.fb_pixel_purchase", "1"),
                ("2025-11-15", "offsite_conversion.fb_pixel_add_to_cart", "99"),
                ("2025-11-15", "link_click", "250"),
            ],
        )
        db.executemany(
            "INSERT INTO conversions VALUES (?, ?, ?)",
            [
                ("2025-11-15", "offsite_conversion.fb_pixel_purchase", "1"),
                ("2025-11-15", "offsite_conversion.fb_pixel_initiate_checkout", "42"),
            ],
        )
        sql = (SQL_DIR / "reconciliation.sql").read_text(encoding="utf-8")
        row = db.execute(sql).fetchone()
        db.close()
        self.assertEqual(row, (1, 1, 1, 1, 0, 0, 1, 1))

    def test_edge_case_dst_nov1_to_nov2_24h_boundary(self) -> None:
        db = make_empty_reconciliation_db()
        # Nov 2, 2025 is US DST fall-back (25-hour day in America/New_York).
        # O_EARLY: 18:00-04:00 to 16:30-05:00 next day = 23.5 elapsed hours (84600s <= 86400s) -> excluded.
        # O_LATE:  18:00-04:00 to 17:30-05:00 next day = 24.5 elapsed hours (88200s >  86400s) -> booked!
        db.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    "O_EARLY",
                    "2025-11-01T18:00:00-04:00",
                    "0",
                    "2025-11-01T18:05:00-04:00",
                    "2025-11-02T16:30:00-05:00",
                    "",
                ),
                (
                    "O_LATE",
                    "2025-11-01T18:00:00-04:00",
                    "0",
                    "2025-11-01T18:05:00-04:00",
                    "2025-11-02T17:30:00-05:00",
                    "",
                ),
            ],
        )
        sql = (SQL_DIR / "reconciliation.sql").read_text(encoding="utf-8")
        recorded, booked, _, _, _, y, _, _ = db.execute(sql).fetchone()
        db.close()
        self.assertEqual((recorded, booked, y), (2, 1, 1))

    def test_end_to_end_generate_and_verify_with_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "case1-output"
            generate.generate(out_dir, 202511)
            verify.verify(out_dir, manifest_path=DATA_DIR / "verification.json")
            key_a = json.loads((out_dir / "answer_keys" / "A" / "truth.json").read_text(encoding="utf-8"))
            key_b = json.loads((out_dir / "answer_keys" / "B" / "truth.json").read_text(encoding="utf-8"))
            self.assertEqual(key_a["overlap"], 59)
            self.assertEqual(key_b["overlap"], 331)
            for key in (key_a, key_b):
                self.assertEqual((key["boundary_in"], key["boundary_out"]), (97, 146))

    def test_verify_raises_friendly_error_on_non_run_directory(self) -> None:
        with self.assertRaises(FileNotFoundError) as ctx:
            verify.verify(DATA_DIR)
        self.assertIn("analyst/A", str(ctx.exception))

    def test_svg_charts_match_sql_renderer_and_leak_no_hidden_keys(self) -> None:
        rendered = render_charts.render_all(ANALYST_DIR, SQL_DIR)
        for name, expected_svg in rendered.items():
            svg_path = ROOT / "assets" / name
            tree = ET.parse(svg_path)
            self.assertTrue(tree.getroot().tag.endswith("svg"))
            actual_svg = svg_path.read_text(encoding="utf-8")
            self.assertEqual(actual_svg, expected_svg)
            for forbidden in ("inflow", "outflow", "Run A", "Run B"):
                self.assertNotIn(forbidden, actual_svg)


if __name__ == "__main__":
    unittest.main()
