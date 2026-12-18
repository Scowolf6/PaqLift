"""Fréquence d’utilisation."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from insights import last_seen, usage
from market import App


class UsageEvidence(unittest.TestCase):
    def setUp(self):
        self.app = App("flatpak", "org.demo.Draw/x86_64/stable", "Dessin", "1")
        self.now = 1_800_000_000

    def test_threshold_and_newest_alias(self):
        limit = self.now - 30 * 86400
        for evidence, expected in (({}, (None, "unknown")),
                                   ({"draw": limit}, (30, "rare")),
                                   ({"draw": limit, "dessin": limit + 1}, (29, "recent"))):
            with self.subTest(evidence=evidence):
                row, = usage([self.app], evidence, days=30, now=self.now)
                self.assertEqual(row[1:], expected)

    def test_future_observations_do_not_replace_valid_history(self):
        xml = ('<applications><application id="org.demo.Draw.desktop" last-seen="123"/>'
               '<application id="org.demo.Draw.desktop" last-seen="456"/></applications>')
        with TemporaryDirectory() as folder:
            path = Path(folder) / "activity.xml"
            path.write_text(xml, encoding="utf-8")
            data = last_seen([path], now=300)
        self.assertEqual(data, {"orgdemodraw": 123, "draw": 123})
