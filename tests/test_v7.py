"""Navigation sur portable et grands caractères."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from PyQt5.QtCore import Qt, QSettings, QPoint
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
import paqlift
import style

APP = QApplication.instance() or paqlift.application()


class View(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings = QSettings(tmp.name+"/demo.ini", QSettings.IniFormat)
        self.w = paqlift.Window(True, settings=self.settings)
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.activateWindow()
        QTest.qWait(25)

    def test_sticky_button(self):
        w = self.w
        w.activate_group(0)
        for width, height in [(1366,654),(1280,720),(1334,708)]:
            w.resize(width, height)
            QTest.qWait(40)
            btn = w.detail.preview
            self.assertTrue(btn.isVisible())
            edge = btn.mapTo(w,QPoint(0,0)).y()+btn.height()
            self.assertLessEqual(edge,height)
            bar = w.detail.scroller.verticalScrollBar()
            bar.setValue(bar.maximum())
            self.assertEqual(btn.mapTo(w,QPoint(0,0)).y()+btn.height(),edge)
        w.resize(740,530)
        QTest.qWait(40)
        self.assertTrue(w.compact and w.more.isVisible())

    def test_grid_filter_and_keyboard(self):
        w = self.w
        w.activate_group(0)
        w.view_btn.click()
        QTest.qWait(60)
        self.assertTrue(w.grid_showing)
        self.assertGreater(w.list.visualRect(w.model.index(1)).x(),w.list.visualRect(w.model.index(0)).x())
        w.set_source("snap")
        self.assertEqual([p.channel for p in w.model.rows],["snap"])
        QTest.keyClick(w.list, Qt.Key_Space)
        self.assertFalse(w.model.marked)
        w.search_all()
        w.search.setText("Movie Lab")
        w.filter_rows()
        self.assertEqual(w.current().channel, "flatpak")
        self.assertFalse(w.detail.purge.isVisible())
        w.view_btn.click()
        self.assertFalse(w.list.isWrapping())
        self.assertTrue(w.list.gridSize().isEmpty())

    def test_recent_and_accent(self):
        w = self.w
        d = w.dashboard
        first = d.rows[0].item
        d.view_all.click()
        self.assertEqual(w.sorter.currentIndex(),3)
        self.assertEqual(first.key,w.current().key)
        w.accent = "iris"
        w.save_settings()
        self.assertEqual(self.settings.value("accent"),"iris")
        self.assertNotEqual(w.colors["accent"],style.palette(w.theme)["accent"])
        self.assertEqual(style.palette("contraste","iris"),style.palette("contraste"))

    def test_restoration_requires_explicit_choice(self):
        from unittest.mock import patch
        import backup
        import workshop
        w = self.w
        def wait(d):
            for _ in range(150):
                QTest.qWait(8)
                if not d.job:
                    return
            self.fail("Timeout")
        with patch("transaction.apply") as admin, patch("market.invoke") as invoke:
            d = workshop.Workshop(w,9)
            self.addCleanup(d.close)
            d.show()
            wait(d)
            d.imported = [backup.parse(dict(kind="apt",key="missing-app",scope="",origin=""))]
            d.open_page(9)
            wait(d)
            self.assertEqual(d.table.chosen()[0],"missing")
            with patch.object(d,"propose") as preview:
                d.restore_one()
                preview.assert_not_called()
                d.demo = d.locked = False
                d.restore_one()
                self.assertEqual(preview.call_args.args[1].app.key,"missing-app")
            admin.assert_not_called()
            invoke.assert_not_called()

    def test_opt_in_only_once_outside_demo(self):
        from unittest.mock import patch
        w = self.w
        with patch("notices.check") as check:
            sample = paqlift.metrics.snapshot(True)
            data = w.data
            self.assertFalse(w.notify_updates)
            w.notify_updates = True
            w.loaded((data,sample))
            check.assert_not_called()
            data.demo = False
            w.notify_updates = False
            w.loaded((data,sample))
            check.assert_not_called()
            w.notify_updates = True
            w.loaded((data,sample))
            w.loaded((data,sample))
            check.assert_called_once()
            w.notify_version("7.3.0")
            self.assertIn("7.3.0",w.notice.text())

    def test_updates_only_on_user_action(self):
        from unittest.mock import patch
        import workshop
        import software
        import market
        w = self.w
        w.demo = w.locked = False
        item = software.Offer(market.App("apt","dessin","Dessin","1"),"2")
        def settle(dialog):
            for _ in range(120):
                QTest.qWait(10)
                if not dialog.job:
                    return
            self.fail("timeout")
        with patch("software.scan",return_value=([item],[])) as scan, patch("software.activate") as apply:
            d = workshop.Workshop(w,10)
            self.addCleanup(d.close)
            d.show()
            settle(d)
            scan.assert_not_called()
            d.scan_btn.click()
            settle(d)
            scan.assert_called_once()
            self.assertEqual(d.table.chosen(),item)
            with patch("software.prepare",return_value=("stamp","report")),patch("workshop.ask",return_value=False):
                d.review_software()
                settle(d)
                apply.assert_not_called()
            with patch("software.prepare",return_value=("stamp","report")),patch("workshop.ask",return_value=True), \
                 patch("workshop.message"),patch("insights.record",return_value=""):
                d.review_software()
                settle(d)
                apply.assert_called_once_with(item,"stamp",False)
