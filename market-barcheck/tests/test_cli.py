import json
from pathlib import Path
import subprocess
import sys
import unittest
from tempfile import NamedTemporaryFile


PROJECT = Path(__file__).resolve().parents[1]


def command(*args):
    return subprocess.run(
        [sys.executable, "-m", "barcheck", *args], cwd=PROJECT,
        capture_output=True, text=True, encoding="utf-8", check=False,
    )


class CliTests(unittest.TestCase):
    def test_bad_data_has_nonzero_exit_and_machine_readable_locations(self):
        result = command("examples/broken.csv", "--json")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertGreater(report["counts"]["error"], 0)
        self.assertTrue(all(isinstance(issue["line"], int) for issue in report["issues"]))

    def test_missing_input_is_distinct_from_bad_data(self):
        result = command("examples/nonexistent.csv", "--json")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("nonexistent.csv", result.stderr)

    def test_strict_mode_rejects_warning_only_input(self):
        with NamedTemporaryFile(dir=PROJECT, suffix=".csv", delete=False) as fixture:
            fixture.write(b"Date,SPY\n2024-01-03,12\n2024-01-02,11\n")
            path = Path(fixture.name)
        try:
            relaxed = command("--wide", "--json", str(path))
            self.assertEqual(relaxed.returncode, 0, relaxed.stderr)
            self.assertEqual(json.loads(relaxed.stdout)["counts"]["warning"], 1)
            self.assertEqual(command("--wide", "--strict", str(path)).returncode, 1)
        finally:
            path.unlink()
