"""Regression tests for file integrity, row locations and market data checks."""
import tempfile
import unittest
from pathlib import Path

from barcheck.core import audit


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
HEADER = "Date,Symbol,Open,High,Low,Close,Volume\n"


class AuditTests(unittest.TestCase):
    def write_csv(self, text):
        # Close before opening from audit() for Windows compatibility.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "prices.csv"
        path.write_bytes(text.encode("utf-8"))
        return path

    def test_clean_long_and_wide_files(self):
        for name, wide, rows in [("clean.csv", False, 4), ("wide.csv", True, 3)]:
            with self.subTest(file=name):
                report = audit(EXAMPLES / name, wide=wide)
                self.assertEqual(report["issues"], [])
                self.assertEqual(report["rows"], rows)
                self.assertEqual(report["symbols"], ["ALPHA", "BRAVO"])

    def test_duplicate_is_scoped_to_symbol(self):
        path = self.write_csv(
            HEADER
            + "2024-01-02,ALPHA,10,11,9,10,100\n"
            + "2024-01-02,BRAVO,10,11,9,10,100\n"
            + "2024-01-02,ALPHA,10,11,9,10,100\n"
        )
        errors = [i for i in audit(path)["issues"] if i["severity"] == "error"]
        self.assertEqual([(i["line"], i["symbol"]) for i in errors], [(4, "ALPHA")])

    def test_broken_file_finishes_and_preserves_input(self):
        path = EXAMPLES / "broken.csv"
        before = path.read_bytes()
        report = audit(path)
        self.assertEqual(before, path.read_bytes())
        self.assertEqual(report["rows"], 6)
        errors = [i for i in report["issues"] if i["severity"] == "error"]
        self.assertEqual({i["line"] for i in errors}, {3, 4, 5, 6})
        self.assertEqual(report["counts"]["error"], len(errors))
        self.assertIn((7, "warning"), [(i["line"], i["severity"]) for i in report["issues"]])

    def test_wide_missing_price_tracks_affected_symbol(self):
        path = self.write_csv("Date,ALPHA,BRAVO\n2024-01-02,11,12\n2024-01-03,,13\n")
        errors = [i for i in audit(path, wide=True)["issues"] if i["severity"] == "error"]
        self.assertEqual([(i["line"], i["symbol"]) for i in errors], [(3, "ALPHA")])

    def test_quoted_multiline_csv_reports_physical_start_line(self):
        path = self.write_csv(
            HEADER.rstrip() + ",Notes\n"
            + '2024-01-02,ALPHA,10,11,9,10,100,"first\nrecord"\n'
            + '2024-01-03,ALPHA,10,11,9,10,-5,"second\nrecord"\n'
        )
        errors = [i for i in audit(path)["issues"] if i["severity"] == "error"]
        self.assertEqual([i["line"] for i in errors], [4])

    def test_bom_and_single_symbol_format(self):
        path = self.write_csv("\ufeffdate,open,high,low,close,volume\n2024-01-02,10,11,9,10,0\n")
        report = audit(path)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["rows"], 1)

    def test_bad_date_nonfinite_prices_and_fractional_volume(self):
        path = self.write_csv(
            HEADER
            + "2024-02-30,ALPHA,10,11,9,10,1\n"
            + "2024-03-01,ALPHA,10,11,9,NaN,1\n"
            + "2024-03-04,ALPHA,10,Infinity,9,10,1\n"
            + "2024-03-05,ALPHA,10,11,9,10,1.5\n"
            + "2024-03-06,ALPHA,10,11,0,10,1\n"
        )
        errors = [i for i in audit(path)["issues"] if i["severity"] == "error"]
        self.assertEqual({i["line"] for i in errors}, {2, 3, 4, 5, 6})
