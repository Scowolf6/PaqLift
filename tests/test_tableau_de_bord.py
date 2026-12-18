"""Tableau de bord."""
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from metrics import daily_counts


class ActivityWindow(unittest.TestCase):
    def test_leap_day_and_both_ends_of_the_ninety_day_window(self):
        today = date(2024, 3, 1)
        lines = [f"{today + timedelta(days=offset)} 09:00:00 install dessin 1 2\n"
                 for offset in (-90, -89, -1, -1, 0, 1)]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "dpkg.log").write_text("".join(lines), encoding="utf-8")
            counts, partial = daily_counts(root, today)
        self.assertFalse(partial)
        self.assertEqual(len(counts), 90)
        self.assertEqual(counts[0], 1)
        self.assertEqual(counts[-3:], (0, 2, 1))
        self.assertEqual(sum(counts), 4)

    def test_future_log_alone_is_not_a_record_of_inactivity(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "dpkg.log").write_text("2025-01-02 12:00:00 remove test 1 2\n")
            counts, _ = daily_counts(root, date(2025, 1, 1))
        self.assertEqual(counts, (None,) * 90)
