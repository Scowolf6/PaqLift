"""Accessibilité et langues."""
import os
import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

import lang
from graph import ActivityPlot
from metrics import Snapshot
from paqlift import application

APP = QApplication.instance() or application()


class AccessibleActivity(unittest.TestCase):
    def make_plot(self, language):
        self.addCleanup(lang.set_language, lang.language)
        lang.set_language(language)
        plot = ActivityPlot(SimpleNamespace(demo=False, zoom=1))
        self.addCleanup(plot.close)
        plot.load(Snapshot(date(2026, 2, 10), (None, 0, 3, 0), None), 4)
        return plot

    def test_french_description_distinguishes_unknown_from_zero(self):
        plot = self.make_plot("fr")
        QTest.keyClick(plot, Qt.Key_Home)
        QTest.keyClick(plot, Qt.Key_Left)
        self.assertIn("Sans données", plot.accessibleDescription())
        QTest.keyClick(plot, Qt.Key_Right)
        self.assertIn("0 opérations", plot.accessibleDescription())

    def test_escape_returns_to_the_latest_active_day_in_english(self):
        plot = self.make_plot("en")
        QTest.keyClick(plot, Qt.Key_End)
        QTest.keyClick(plot, Qt.Key_Right)
        self.assertEqual(plot.cursor, 3)
        QTest.keyClick(plot, Qt.Key_Escape)
        self.assertEqual(plot.cursor, 2)
        self.assertIn("Feb 9", plot.accessibleDescription())
        self.assertIn("3 operations", plot.accessibleDescription())
        self.assertIn("arrows", plot.accessibleDescription())
