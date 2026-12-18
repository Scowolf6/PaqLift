"""Parcours Qt de mise à jour. Les réponses réseau et polkit sont simulées."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from catalogue import ReadError, demo_catalogue
from paqlift import Window, application
from style import VERSION
from workshop import Workshop
import metrics


APP = QApplication.instance() or application()
OFFER = ("7.2.1", "a"*64)


class UpdateScreen(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        prefs = QSettings(str(Path(tmp.name)/"test.ini"), QSettings.IniFormat)
        with patch("transaction.installed", return_value=True):
            self.win = Window(settings=prefs, auto=False)
        data = demo_catalogue()
        data.demo = False
        self.win.loaded((data, metrics.snapshot(True)))
        self.win.show()
        self.addCleanup(self.win.close)
        with patch("releases.check") as call, patch("updates.check") as apt:
            self.d = Workshop(self.win, 6)
            self.d.show()
            self.wait()
            call.assert_not_called()
            apt.assert_not_called()
        self.addCleanup(self.d.close)
        self.card = self.d.release

    def wait(self):
        for _ in range(250):
            QTest.qWait(8)
            if self.d.job is None:
                break
        self.assertIsNone(self.d.job)
        APP.processEvents()

    def search(self, offer=OFFER):
        with patch("releases.check", return_value=offer) as call:
            self.card.check_btn.click()
            self.wait()
            call.assert_called_once_with(VERSION)

    def test_check_then_install_uses_one_prompt_and_restarts(self):
        self.assertTrue(self.card.check_btn.isEnabled())
        self.assertFalse(self.card.install_btn.isEnabled())
        with patch("transaction.apply") as admin, patch("updateview.os.execv",side_effect=OSError) as launch:
            self.search()
            admin.assert_not_called()
            self.assertIn(OFFER[0], self.card.headline.text())
            self.assertTrue(self.card.install_btn.isEnabled())

            def process(action, checksum, versions, read_only, progress):
                for stage in ("download", "verify", "install", "confirm"):
                    progress(stage)

            admin.side_effect = process
            self.card.install_btn.click()
            self.card.install()
            self.d.reject()
            self.assertTrue(self.d.isVisible())
            self.wait()
            self.assertTrue(self.d.restarting)
            self.assertEqual(self.card.progress.value(), 5)
            admin.assert_called_once()
            self.assertEqual(admin.call_args.args, ("github-update", OFFER[1], [VERSION, OFFER[0]]))
            self.assertFalse(admin.call_args.kwargs["read_only"])
            QTest.qWait(1150)
            launch.assert_called_once_with("/usr/bin/paqlift", ["/usr/bin/paqlift"])
            self.assertFalse(self.d.restarting)
            self.assertIn("rouvrez", self.card.note.text())

    def test_check_failure_or_no_offer_clears_previous_update(self):
        with patch("transaction.apply") as admin:
            self.search()
            with patch("releases.check", side_effect=OSError("offline")):
                self.card.check_btn.click()
                self.wait()
            self.assertIsNone(self.card.offer)
            self.assertFalse(self.card.install_btn.isEnabled())
            self.assertIn("offline", self.card.note.text())
            self.search(None)
            self.assertFalse(self.card.install_btn.isEnabled())
            self.card.install()
            admin.assert_not_called()

    def test_cancelled_authentication_never_restarts(self):
        self.search()
        with patch("transaction.apply", side_effect=ReadError("Annulation")), patch("updateview.os.execv") as launch:
            self.card.install_btn.click()
            self.wait()
            self.assertFalse(self.card.install_btn.isEnabled())
            self.assertTrue(self.card.check_btn.isEnabled())
            self.assertIn("Annulation", self.card.note.text())
            self.assertFalse(self.d.restarting)
            launch.assert_not_called()

    def test_read_only_and_compact_mode(self):
        self.d.locked = True
        self.d.resize(430, 500)
        self.search()
        self.assertTrue(self.card.check_btn.isEnabled())
        self.assertFalse(self.card.install_btn.isEnabled())
        self.assertEqual(self.d.host.horizontalScrollBar().maximum(), 0)
        with patch("transaction.apply") as admin:
            self.card.install()
            admin.assert_not_called()
        with patch("updates.check",return_value=None) as apt, patch("updates.timer_state",return_value=False):
            QTest.keyClick(self.d.apt_toggle, Qt.Key_Space)
            self.wait()
            self.assertTrue(self.d.apt_panel.isVisible())
            self.d.apt_toggle.click()
            self.assertFalse(self.d.apt_panel.isVisible())
            apt.assert_called_once()
