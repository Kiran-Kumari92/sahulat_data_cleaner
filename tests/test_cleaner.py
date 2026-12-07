"""Automated tests. Run: python -m pytest tests -v   (or: python -m unittest discover tests)"""
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.data_cleaner import parse_date_value, parse_price_value, run_cleaning, detect_issues
from src.data_loader import DataLoadError, load_csv
from src.exporter import export_all
from src.visualizer import save_static_charts

ORIGINAL = ROOT / "data" / "original" / "bookings_messy.csv"
COLS = "booking_id,customer_id,provider_id,service_id,area,booked_at,scheduled_for,status,quoted_price_pkr,channel\n"


def write_csv(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    f.write(text); f.close()
    return f.name


class TestNormalData(unittest.TestCase):
    """TEST 1: ordinary records load and clean successfully."""
    def test_normal_records(self):
        path = write_csv(COLS + "B1,C1,P1,S001,Clifton,2025-01-01 10:00:00,2025-01-02,Completed,3000,App\n"
                                "B2,C2,P2,S002,DHA,2025-01-03 11:00:00,2025-01-04,Pending,1500,Web\n")
        res = run_cleaning(load_csv(path))
        self.assertEqual(len(res["clean_df"]), 2)
        self.assertEqual(res["summary"]["duplicates_removed"], 0)
        self.assertTrue((res["clean_df"]["dq_flags"] == "").all())

    def test_real_starter_file_and_original_untouched(self):
        before = ORIGINAL.read_bytes()
        df = load_csv(ORIGINAL)
        res = run_cleaning(df)
        self.assertEqual(res["summary"]["records_before"], 8133)
        self.assertEqual(res["summary"]["duplicates_removed"], 60)
        self.assertEqual(len(df), 8133)                      # input DataFrame not modified
        self.assertEqual(before, ORIGINAL.read_bytes())      # file on disk not modified
        self.assertEqual(res["summary"]["issues_after"]["non_iso_dates"], 0)


class TestInvalidData(unittest.TestCase):
    """TEST 2: bad dates / prices / duplicates are handled safely and reported."""
    def setUp(self):
        self.path = write_csv(COLS +
            "B1,C1,P1,S001,  clifton ,16/08/2025 19:00,2025-08-18,completed,1500 PKR,App\n"
            "B2,C2,P2,S002,DHA,not-a-date,2025-08-18,Pending,-1,Web\n"
            "B3,C3,P3,S003,DHA,2025-08-01 10:00:00,2025-08-02,Pending,9999999,Web\n"
            "B4,C4,P4,S004,DHA,2025-08-01 10:00:00,2025-08-02,Pending,,Web\n"
            "B4,C4,P4,S004,DHA,2025-08-01 10:00:00,2025-08-02,Pending,,Web\n")
        self.res = run_cleaning(load_csv(self.path))
        self.df = self.res["clean_df"]

    def test_text_amount_and_date_converted(self):
        row = self.df.iloc[0]
        self.assertEqual(row["quoted_price_pkr"], "1500")
        self.assertEqual(row["booked_at"], "2025-08-16 19:00:00")
        self.assertEqual(row["area"], "Clifton")
        self.assertEqual(row["status"], "Completed")

    def test_invalid_values_flagged_not_invented(self):
        self.assertEqual(self.df.iloc[1]["booked_at"], "")
        self.assertIn("invalid_date:booked_at", self.df.iloc[1]["dq_flags"])
        self.assertEqual(self.df.iloc[1]["quoted_price_pkr"], "")      # negative -> unknown
        self.assertEqual(self.df.iloc[2]["quoted_price_pkr"], "")      # placeholder -> unknown
        self.assertIn("missing_price", self.df.iloc[3]["dq_flags"])

    def test_duplicate_removed(self):
        self.assertEqual(self.res["summary"]["duplicates_removed"], 1)
        self.assertEqual(len(self.df), 4)

    def test_parsers(self):
        self.assertEqual(parse_price_value("1,500 PKR")[0], 1500.0)
        self.assertEqual(parse_price_value("abc")[1], "non_numeric")
        self.assertEqual(parse_price_value("-1")[1], "negative")
        self.assertEqual(parse_date_value("05/08/2025").month, 8)       # day-first
        self.assertIsNone(parse_date_value("31/02/2025"))


class TestEdgeCases(unittest.TestCase):
    """TEST 3: missing file, empty dataset, unexpected columns, bad export path, no crashes."""
    def test_missing_file(self):
        with self.assertRaises(DataLoadError):
            load_csv("does_not_exist.csv")

    def test_empty_file(self):
        with self.assertRaises(DataLoadError):
            load_csv(write_csv(""))

    def test_headers_only(self):
        with self.assertRaises(DataLoadError):
            load_csv(write_csv(COLS))

    def test_unexpected_columns_still_clean(self):
        res = run_cleaning(load_csv(write_csv("foo,bar\n1,a\n1,a\n2,b\n")))
        self.assertEqual(len(res["clean_df"]), 2)
        self.assertEqual(res["summary"]["duplicates_removed"], 1)

    def test_export_failure_gives_clear_error(self):
        df = pd.DataFrame({"a": ["1"]})
        res = run_cleaning(df)
        blocker = write_csv("x")   # a FILE where a folder is needed
        with self.assertRaises(OSError):
            export_all(res["clean_df"], df, res["summary"], [], "x.csv", Path(blocker) / "sub", Path(blocker) / "sub2")

    def test_charts_with_no_usable_columns(self):
        df = pd.DataFrame({"x": ["1", "2"]})
        res = run_cleaning(df)
        with self.assertRaises(ValueError):
            save_static_charts(res["clean_df"], res["summary"], tempfile.mkdtemp())

    def test_charts_real_data(self):
        res = run_cleaning(load_csv(ORIGINAL))
        out = tempfile.mkdtemp()
        charts = save_static_charts(res["clean_df"], res["summary"], out)
        self.assertGreaterEqual(len(charts), 3)
        self.assertTrue(all(Path(c["path"]).stat().st_size > 1000 for c in charts))


if __name__ == "__main__":
    unittest.main()
