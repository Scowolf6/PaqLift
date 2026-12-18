"""Le tableau de bord ne modifie aucun paquet. Tous les essais sont hors écran."""
import gzip
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))

from PyQt5.QtCore import Qt, QPoint, QSettings
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
import lang
import metrics
import graph
from paqlift import Window, application, demo_catalogue
from workshop import Workshop

APP = QApplication.instance() or application()
TODAY = date(2026, 2, 3)


class Journal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_count_and_gaps(self):
        (self.root/"dpkg.log").write_text(
            "2026-02-02 06:30:00 install aaa:amd64 <none> 1\n"
            "2026-02-02 06:30:00 status installed aaa:amd64 1\n"
            "2026-02-02 06:30:01 upgrade aaa:amd64 1 2\n"
            "2026-02-03 10:12:32 remove aaa:amd64 2 <none>\n"
            "2026-02-04 10:12:32 install future 0 1\n")
        with gzip.open(self.root/"dpkg.log.2.gz", "wt") as out:
            out.write("2026-01-31 07:50:00 purge test 1 2\n")
        counts, partial = metrics.daily_counts(self.root, TODAY)
        self.assertFalse(partial)
        self.assertEqual(len(counts), 90)
        self.assertEqual(counts[-5:], (None, 1, 0, 2, 1))
        self.assertIsNone(counts[0])

    def test_unavailable_is_not_zero(self):
        values, partial = metrics.daily_counts(self.root, TODAY)
        self.assertTrue(all(v is None for v in values))
        with patch("metrics.shutil.disk_usage", side_effect=OSError):
            self.assertIsNone(metrics.snapshot(False, TODAY, self.root).disk)

    def test_ignored_symlink_and_invalid_gzip(self):
        (self.root/"notes").write_text("2026-02-02 00:00:00 remove test 0 1\n")
        (self.root/"dpkg.log").symlink_to(self.root/"notes")
        (self.root/"dpkg.log.2.gz").write_bytes(b"not a compressed file")
        values, partial = metrics.daily_counts(self.root, TODAY)
        self.assertTrue(partial)
        self.assertTrue(all(v is None for v in values))

    def test_demo_is_fully_local(self):
        with patch("metrics.daily_counts") as logs, patch("metrics.shutil.disk_usage") as disk:
            demo = metrics.snapshot(True, TODAY)
        self.assertEqual(len(demo.activity), 90)
        self.assertEqual(demo.disk[0], demo.disk[1]+demo.disk[2])
        logs.assert_not_called()
        disk.assert_not_called()

    def test_axis_range(self):
        for value in (0, 1, 3, 5, 47, 70, 6103, 100000, 123456789):
            self.assertGreaterEqual(graph.axis_step(value)*4, value)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(lang.set_language, "fr")
        self.prefs = QSettings(str(Path(tmp.name)/"ui.ini"), QSettings.IniFormat)
        self.win = Window(True, settings=self.prefs)
        self.addCleanup(self.win.close)
        self.win.resize(1300, 814)
        self.win.show()
        self.win.activateWindow()
        QTest.qWait(25)
        self.d = self.win.dashboard

    def test_start_and_theme_persistence(self):
        self.assertTrue(self.win.on_home)
        self.assertTrue(self.d.isVisible())
        self.assertEqual(self.win.theme, "sombre")
        self.assertEqual([m.count for m in self.d.metrics], ["12", "15", "2"])
        self.win.theme_btn.click()
        self.assertEqual(self.prefs.value("theme"), "clair")
        self.assertTrue(self.win.on_home)
        self.assertEqual(self.win.colors["side"], "#fbfbfc")
        self.win.theme_btn.click()
        self.assertEqual(self.win.theme, "sombre")

    def test_legacy_preference_and_english(self):
        self.prefs.setValue("theme", "clair")
        self.prefs.setValue("language", "en")
        other = Window(True, settings=self.prefs)
        self.addCleanup(other.close)
        self.assertEqual(other.theme, "clair")
        self.assertEqual(other.title.value, "Dashboard")
        self.assertIn("operations", other.dashboard.total.value)
        self.assertEqual(other.dashboard.metrics[1].title, "Installed packages")

    def test_actions_and_shortcuts(self):
        for metric in self.d.metrics:
            metric.click()
            self.assertEqual(self.win.group, metric.group)
            self.assertFalse(self.win.on_home)
            self.win.home_button.click()
            self.assertTrue(self.win.on_home)
        QTest.keyClick(self.win, Qt.Key_K, Qt.ControlModifier)
        self.assertTrue(self.win.search.hasFocus())
        self.assertEqual(self.win.group, 1)
        QTest.keyClicks(self.win.search, "blender")
        QTest.qWait(150)
        self.assertIn("blender", [r.key for r in self.win.model.rows])
        QTest.keyClick(self.win, Qt.Key_0, Qt.AltModifier)
        self.assertTrue(self.win.on_home)

    def test_selected_application(self):
        target = self.d.rows[1].item.key
        self.d.rows[1].click()
        self.assertEqual(self.win.current().key, target)
        self.assertFalse(self.win.model.marked)
        self.win.home()
        if self.d.recent:
            self.d.switch_order.click()
        self.d.view_all.click()
        self.assertEqual(self.win.sorter.currentIndex(), 1)
        self.assertEqual(self.win.current().key, "blender")

    def test_period_and_graph_keyboard(self):
        for n in (7, 30, 90):
            self.d.buttons.button(n).click()
            self.assertEqual(len(self.d.graph.series), n)
            self.assertEqual(self.d.total.value, graph.operation(sum(self.d.graph.series)))
            QTest.keyClick(self.d.graph, Qt.Key_Home)
            QTest.keyClick(self.d.graph, Qt.Key_Right)
            self.assertEqual(self.d.graph.cursor, 1)
            QTest.keyClick(self.d.graph, Qt.Key_End)
            self.assertEqual(self.d.graph.cursor, n-1)
            QTest.mouseClick(self.d.graph, Qt.LeftButton, pos=QPoint(1, 50))
            self.assertEqual(self.d.graph.cursor, 0)
            self.assertIn("opération", self.d.graph.accessibleDescription())
        self.win.reload()
        self.assertEqual(self.d.period, 90)

    def test_hidden_selection_cannot_trigger_preview(self):
        self.win.activate_group(0)
        self.win.model.mark_all()
        self.win.home()
        with patch.object(self.win, "preview") as call:
            QTest.keyClick(self.win, Qt.Key_Return, Qt.ControlModifier)
            call.assert_not_called()

    def test_missing_and_partial(self):
        data = demo_catalogue()
        data.orphans_known = False
        self.d.refresh(data, metrics.Snapshot(TODAY, (None,)*90, None))
        self.assertEqual(self.d.total.value, "—")
        self.assertEqual(self.d.metrics[-1].count, "—")
        self.assertFalse(self.d.grab().isNull())
        self.d.refresh(data, metrics.Snapshot(TODAY, (None,)*89+(6,), None))
        self.assertIn("partiel", self.d.total.value)
        self.assertFalse(self.d.grab().isNull())

    def test_menu_and_widths(self):
        self.win.collapse_btn.click()
        self.assertFalse(self.win.rail.isVisible())
        self.win.menu.click()
        self.assertTrue(self.win.rail.isVisible())
        self.win.resize(736, 590)
        QTest.qWait(50)
        self.assertFalse(self.win.rail.isVisible())
        self.win.menu.click()
        self.assertTrue(self.win.drawer)
        self.win.home_button.click()
        self.assertFalse(self.win.drawer)
        self.assertTrue(self.d.isVisible())

    def test_layout_and_zoom(self):
        for width, height in [(1920, 1080), (1366, 768), (1024, 600), (800, 600), (736, 590), (640, 480), (480, 740), (420, 560)]:
            self.win.resize(width, height)
            QTest.qWait(30)
            self.assertEqual(self.win.width(), width)
            self.assertEqual(self.d.horizontalScrollBar().maximum(), 0)
            self.assertGreater(self.d.graph.height(), 110)
            self.assertFalse(self.win.grab().isNull())
            if width >= 736 and height >= 590:
                self.assertEqual(self.d.verticalScrollBar().maximum(), 0, (width, height))
            if width < 550:
                self.assertGreater(self.d.metrics[1].y(), self.d.metrics[0].y())
                self.assertGreater(self.d.disk_card.y(), self.d.apps_card.y())
        self.win.zoom = 2.0
        self.win.theme = "contraste"
        self.win.save_settings()
        QTest.qWait(40)
        self.assertEqual(self.d.horizontalScrollBar().maximum(), 0)
        self.assertIn("Accueil", self.win.title.value)
        self.assertGreater(self.d.verticalScrollBar().maximum(), 0)
        self.assertFalse(self.d.grab().isNull())

    def test_cache_category_does_not_change_list(self):
        self.win.activate_group(1)
        with patch.object(self.win, "show_cache") as cache:
            self.win.categories.setCurrentIndex(8)
            self.win.categories.activated.emit(8)
            cache.assert_called_once()
            self.assertEqual(self.win.categories.currentIndex(), 1)

    def test_responsive_tools(self):
        dialog = Workshop(self.win)
        self.addCleanup(dialog.close)
        dialog.show()
        for _ in range(100):
            QTest.qWait(10)
            if dialog.job is None:
                break
        self.assertIsNone(dialog.job)
        for w, h in [(1030, 703), (720, 540), (420, 570), (1030, 735)]:
            dialog.resize(w, h)
            QTest.qWait(55)
            self.assertEqual(dialog.combo.isVisible(), w < 885)
            self.assertEqual(dialog.title.isVisible(), w >= 885)
            self.assertEqual(dialog.host.horizontalScrollBar().maximum(), 0)
            self.assertFalse(dialog.grab().isNull())
