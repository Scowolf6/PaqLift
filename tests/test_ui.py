"""Parcours Qt hors écran, sans autorisation ni retrait réel."""
import csv
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from PyQt5.QtCore import Qt, QSettings, QPoint
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog
from paqlift import application, Window, Review, simulate, demo_catalogue
from dialogs import write_csv

APP = QApplication.instance() or application()


class Interface(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.prefs = QSettings(str(Path(self.temp.name)/"qa.ini"), QSettings.IniFormat)
        self.w = Window(True, settings=self.prefs, overview=False)
        self.w.show()
        self.w.activateWindow()
        QTest.qWait(20)

    def tearDown(self):
        self.w.close()
        APP.processEvents()
        self.temp.cleanup()

    def test_focus_search_and_reset(self):
        QTest.keyClick(self.w, Qt.Key_F, Qt.ControlModifier)
        self.assertTrue(self.w.search.hasFocus())
        QTest.keyClicks(self.w.search, "vlc")
        QTest.qWait(180)
        self.assertEqual(self.w.current().key, "vlc")
        self.assertEqual(len(self.w.model.rows), 1)
        self.w.search.setText("aucuntruc")
        QTest.qWait(180)
        self.assertFalse(self.w.targets())
        self.w.recover.click()
        QTest.qWait(180)
        self.assertEqual(len(self.w.model.rows), 12)

    def test_check_by_mouse_and_keyboard(self):
        view = self.w.list
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=QPoint(25, 30))
        self.assertEqual(self.w.model.marked, {"blender"})
        QTest.keyClick(view, Qt.Key_Down)
        QTest.keyClick(view, Qt.Key_Space)
        self.assertEqual(len(self.w.model.marked), 2)
        QTest.keyClick(view, Qt.Key_A, Qt.ControlModifier)
        self.assertEqual(len(self.w.model.marked), 8)
        self.w.clear_marks()
        self.assertFalse(self.w.model.marked)

    def test_switches_and_sort(self):
        self.w.reduced = True
        self.w.sorter.setCurrentIndex(1)
        self.assertEqual(self.w.model.rows[0].key, "blender")
        self.w.nav[6].click()
        self.assertEqual(len(self.w.model.rows), 2)
        self.w.all.click()
        self.w.categories.activated.emit(7)
        self.assertFalse(self.w.model.marked)
        self.assertFalse(self.w.detail.purge.isEnabled())
        self.assertTrue(self.w.detail.purge.isChecked())
        self.w.nav[0].click()
        self.assertFalse(self.w.detail.purge.isChecked())
        self.assertIsNone(self.w.anim)

    def test_small_window_zoom_and_contrast(self):
        self.w.resize(800, 600)
        APP.processEvents()
        self.assertTrue(self.w.more.isVisible())
        self.assertFalse(self.w.panel.isVisible())
        self.w.menu.click()
        self.assertTrue(self.w.rail.isVisible())
        self.w.nav[1].click()
        self.w.categories.activated.emit(4)
        self.assertTrue(self.w.work.isVisible())
        self.w.theme = "contraste"
        self.w.zoom = 2
        self.w.save_settings()
        APP.processEvents()
        self.assertEqual(self.prefs.value("zoom", type=int), 200)
        self.w.scale(0)
        self.assertEqual(self.w.zoom, 1)
        self.w.toggle_theme()
        self.assertEqual(self.w.theme, "clair")

    def test_demo_cannot_execute(self):
        with patch("transaction.apply") as apply:
            self.w.execute("purge", "", ["blender"])
            apply.assert_not_called()
        preview = Review(self.w, self.w.data, simulate(self.w.data, ["blender"]), False, False)
        self.assertFalse(preview.approvable)
        self.assertFalse(hasattr(preview, "confirm"))

    def test_confirmation_is_opt_in(self):
        data = demo_catalogue()
        plan = simulate(data, ["blender"])
        data.demo = False
        review = Review(self.w, data, plan, False, False)
        self.assertFalse(review.confirm.isEnabled())
        review.agree.click()
        self.assertTrue(review.confirm.isEnabled())
        self.assertFalse(Review(self.w, data, plan, False, True).approvable)

    def test_async_simulation(self):
        with patch("paqlift.Review.exec_", return_value=QDialog.Rejected) as show:
            self.w.detail.preview.click()
            for _ in range(80):
                QTest.qWait(15)
                if self.w.job is None:
                    break
            self.assertIsNone(self.w.job)
            show.assert_called_once()
            self.assertTrue(self.w.list.isEnabled())

    def test_export(self):
        dest = Path(self.temp.name)/"test.csv"
        self.w.model.rows[0].summary = "=NOT_A_FORMULA()"
        write_csv(dest, self.w.model.rows)
        with dest.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, delimiter=";"))
            self.assertEqual(len(rows), 13)
            self.assertEqual(rows[1][1], "blender")
            self.assertEqual(rows[1][-2], "APT")
            self.assertIn("Snap",[row[-2] for row in rows])
            self.assertTrue(rows[1][-1].startswith("'="))

    def test_recent_order_is_available_on_narrow_windows(self):
        self.w.resize(490, 610)
        APP.processEvents()
        self.assertTrue(self.w.sort_button.isVisible())
        self.w.sorter.setCurrentIndex(3)
        self.assertEqual(self.w.list.currentIndex().row(), 0)
        self.assertIn("récemment", self.w.sort_button.accessibleName())
        self.assertIsNone(self.w.model.rows[-1].installed)
        self.w.sorter.setCurrentIndex(4)
        self.assertEqual(self.w.current().installed, min(x.installed for x in self.w.model.rows if x.installed))

    def test_rapid_navigation(self):
        for i in range(8):
            self.w.activate_group(i)
            QTest.qWait(4)
        QTest.qWait(200)
        self.assertIsNone(self.w.anim)
        self.assertEqual(self.w.group, 7)

    def test_personal_launcher_is_searchable_but_never_an_apt_target(self):
        from localapps import attach
        root = Path(self.temp.name)
        menu = root / "applications"
        menu.mkdir()
        (menu/"my-tool.desktop").write_text("[Desktop Entry]\nType=Application\nName=Mon outil\nExec=false\n")
        data = self.w.data
        data.demo = False
        attach(data, root)
        self.w.filter_rows(first=True)
        self.w.model.mark_all()
        self.assertEqual(len(self.w.model.marked), 8)
        self.assertTrue(self.w.model.marked.issubset(data.entries))
        self.w.search.setText("mon outil")
        self.w.filter_rows()
        self.assertFalse(self.w.model.marked)
        self.assertTrue(self.w.current().local)
        self.assertFalse(self.w.all.isEnabled())
        self.assertTrue(self.w.detail.purge.isHidden())
        index = self.w.model.index(0)
        self.assertFalse(self.w.model.flags(index) & Qt.ItemIsUserCheckable)
        self.assertFalse(self.w.model.setData(index, Qt.Checked, Qt.CheckStateRole))
        self.w.search_all()
        self.w.search.setText("mon outil")
        self.w.filter_rows()
        self.assertEqual(self.w.current().name, "Mon outil")
        with patch("paqlift.simulate") as simulate_apt, patch("paqlift.message") as info:
            self.w.preview(False)
            info.assert_called_once()
            simulate_apt.assert_not_called()

    def test_recent_sort_survives_refresh_and_is_specific_to_applications(self):
        self.w.sorter.setCurrentIndex(3)
        self.w.activate_group(1)
        self.assertEqual(self.w.sorter.currentIndex(), 0)
        self.w.activate_group(0)
        self.w.loaded(self.w.data)
        self.assertEqual(self.w.sorter.currentIndex(), 3)
        self.assertEqual(self.w.list.currentIndex().row(), 0)
        self.assertEqual(self.prefs.value("sort/0", type=int), 3)
