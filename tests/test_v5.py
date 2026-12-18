"""Tests de PaqLift 5 sans toucher aux applications et au compte de la machine."""
import gzip
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/"src"))

import catalogue as cat
import desktop
import insights as stats
import lang
import market
import startup
import transaction as tr
import updates
from PyQt5.QtCore import QSettings
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QComboBox, QLineEdit, QPushButton
from paqlift import Window, application
from workshop import Workshop

APP = QApplication.instance() or application()
ReadError = cat.ReadError
ICON = BASE/"assets/paqlift-256.png"
ENTRY = BASE/"packaging/paqlift.desktop"
KIND = "org.demo.Draw/x86_64/stable"
SAMPLE = "org.demo.Draw\tx86_64\tstable\tDraw Studio\t1.2\tflathub\t2.5 MiB\n"


class LocalTest(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.root = Path(space.name)
        self.addCleanup(lang.set_language, "fr")

    def file(self, name, data):
        path = self.root/name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(data, encoding="utf-8")
        return path


class Shortcuts(LocalTest):
    def test_localized_desktop_and_trust(self):
        self.file('.config/user-dirs.dirs', 'XDG_DESKTOP_DIR="$HOME/Mon bureau"\n')
        target = desktop.location(self.root)
        self.assertEqual(target, self.root/"Mon bureau")
        with patch("desktop.subprocess.run") as execute:
            execute.return_value.returncode = 0
            path, trusted = desktop.install(target, ENTRY, ICON)
            self.assertTrue(trusted)
            self.assertEqual(execute.call_args[0][0], ["/usr/bin/gio", "set", str(path), "metadata::trusted", "true"])
        self.assertTrue(os.access(path, os.X_OK))
        self.assertIn("Icon="+str(ICON), path.read_text())
        self.assertIn("\nExec=/usr/bin/paqlift\n", path.read_text())
        self.assertNotIn("NoDisplay=true", path.read_text())
        subprocess.run(["desktop-file-validate", str(path)], check=True)
        path.chmod(0o600)
        desktop.install(target, ENTRY, ICON, False)
        self.assertTrue(os.access(path, os.X_OK))

    def test_foreign_shortcut_and_symlink(self):
        path = self.file("Bureau/PaqLift.desktop", "Keep this")
        with self.assertRaises(OSError):
            desktop.install(path.parent, ENTRY, ICON, False)
        self.assertEqual(path.read_text(), "Keep this")
        path.unlink()
        path.symlink_to(ENTRY)
        with self.assertRaises(OSError):
            desktop.install(path.parent, ENTRY, ICON, False)
        self.assertTrue(path.is_symlink())

    def test_disabled_or_missing_desktop(self):
        with self.assertRaises(OSError):
            desktop.install(Path.home(), ENTRY, ICON, False)
        with self.assertRaises(OSError):
            desktop.install(self.root/"missing", ENTRY, ICON, False, True)
        self.assertFalse((self.root/"missing").exists())

    def test_first_launch_respects_user_deletion(self):
        with patch.object(desktop, "ENTRY", ENTRY), patch.object(desktop, "install") as run, \
             patch.object(desktop, "state_dir", return_value=self.root):
            desktop.create_once()
            desktop.create_once()
            run.assert_called_once_with(automatic=True)


class PackageManagers(LocalTest):
    def test_no_optional_engines(self):
        with patch("market.os.access", return_value=False), patch("market.invoke") as invoke:
            apps, warnings = market.inventory()
        self.assertFalse(apps)
        self.assertEqual(len(warnings), 2)
        invoke.assert_not_called()

    def test_snap_metadata_and_protected_base(self):
        self.file("snap/draw/22/meta/snap.yaml", "name: draw\ntype: app\napps:\n  draw:\n")
        self.file("files/draw_22.snap", "x"*2048)
        text = ("Name Version Rev Tracking Publisher Notes\n"
              "draw 1 22 latest/stable demo -\ncore24 1 2 latest/stable demo base\n"
              "helper 1 11 stable test -\n")
        data = market.parse_snap(text, self.root/"snap", self.root/"files")
        self.assertEqual(len(data), 3)
        self.assertEqual(data[0].kib, 2)
        self.assertEqual(market.snap_command("snap-remove", data[0].stamp, ["draw"], data),
                         [market.SNAP, "remove", "draw"])
        for app in data[1:]:
            self.assertTrue(app.protected)
            with self.assertRaises(ReadError):
                market.snap_command("snap-remove", app.stamp, [app.key], data)
        with self.assertRaises(ReadError):
            market.snap_command("snap-remove", "stale", ["draw"], data)

    def test_snap_reinstall_and_validation(self):
        for key in ("--classic", "app xyz", "/tmp/demo", "app_test", "foo;bar"):
            with self.assertRaises(ReadError):
                market.snap_command("snap-install", tr.digest(["snap-install", key]), [key], [])
        digest = tr.digest(["snap-install", "demo"])
        self.assertEqual(market.snap_command("snap-install", digest, ["demo"], []), [market.SNAP, "install", "demo"])

    def test_flatpak_scopes_and_reference(self):
        user = market.parse_flatpak(SAMPLE, "user")[0]
        system = market.parse_flatpak(SAMPLE, "system")[0]
        self.assertEqual(user.key, KIND)
        self.assertEqual(user.kib, 2560)
        self.assertNotEqual(user.stamp, system.stamp)
        cmd = market.flat_command(user, installed=[system, user])
        self.assertIn("--user", cmd)
        self.assertNotIn("--delete-data", cmd)
        self.assertEqual(cmd[-1], "app/"+KIND)
        with self.assertRaises(ReadError):
            market.flat_command(user, installed=[system])
        self.assertEqual(market.flat_command(system, True, [])[-2:], ["flathub", "app/"+KIND])

    def test_invalid_flatpak_args_and_lock(self):
        self.assertFalse(market.parse_flatpak(SAMPLE.replace("stable", "../../foo"), "user"))
        invalid = market.App("flatpak", KIND, "App", "2", "user", "--user")
        with self.assertRaises(ReadError):
            market.flat_command(invalid, True, [])
        with patch.object(market, "invoke") as run, self.assertRaises(ReadError):
            market.change_flatpak(invalid, True, True)
        run.assert_not_called()

    def test_restore_plan(self):
        plan = "Inst libapp (2 demo)\nInst app (1 demo)\nConf libapp (2 demo)\nConf app (1 demo)\n"
        stamp, raw, cmd = market.apt_install_plan("app:amd64", lambda _:plan)
        self.assertEqual(raw, plan)
        self.assertIn("--no-remove", cmd)
        self.assertIn("--no-upgrade", cmd)
        self.assertNotEqual(stamp, market.apt_install_plan("app:amd64", lambda _:plan.replace("2", "3"))[0])
        for report in ("", plan+"Remv other\n", plan+"Conf unknown\n", plan.replace("app (1", "app [0] (1")):
            with self.assertRaises(ReadError):
                market.apt_install_plan("app", lambda _:report)
        for name in ("uninstallpro", "--help", "demo-:amd64", "*.py"):
            with self.assertRaises(ReadError):
                market.apt_install_plan(name, lambda _:plan)


class SystemUpdates(LocalTest):
    plan = "Inst uninstallpro [5.0.0] (5.1.0 PaqLift [all])\nConf uninstallpro (5.1.0 PaqLift [all])\n"

    def test_only_paqlift_and_exact_version(self):
        old, new, stamp = updates.check(lambda _:self.plan)
        self.assertEqual((old, new), ("5.0.0", "5.1.0"))
        cmd = updates.action("update", stamp, [], lambda _:self.plan)
        self.assertIn("--only-upgrade", cmd)
        self.assertEqual(cmd[-1], "uninstallpro=5.1.0")
        with self.assertRaises(ReadError):
            updates.action("update", stamp, [], lambda _:self.plan.replace("5.1.0", "5.1.1"))

    def test_reject_changes_to_other_packages(self):
        self.assertIsNone(updates.check(lambda _:"No changes\n"))
        for changes in ("Remv dependency\n", "Inst extra (1 demo)\n", "Conf extra\n", "Inst uninstallpro [4] (5 demo)\n"):
            with self.assertRaises(ReadError):
                updates.check(lambda _:self.plan+changes)

    def test_refuse_reinstall_and_downgrade(self):
        for proposed in ("4.0.0", "5.0.0", "5.0.0~rc1"):
            with self.assertRaises(ReadError):
                updates.check(lambda _:self.plan.replace("5.1.0", proposed))

    def test_opt_in_timer(self):
        sig = tr.digest(["timer-on", updates.TIMER])
        self.assertEqual(updates.action("timer-on", sig, []), [updates.CTL, "enable", "--now", updates.TIMER])
        with self.assertRaises(ReadError):
            updates.action("timer-off", sig, [])
        with self.assertRaises(ReadError):
            updates.action("timer-on", sig, ["other.timer"])
        with patch("updates.os.path.isdir", return_value=False):
            self.assertIsNone(updates.timer_state())


class Activity(LocalTest):
    def test_private_history(self):
        path = self.root/"state/history.db"
        store = stats.History(path)
        self.assertEqual(store.read(), [])
        item = market.parse_flatpak(SAMPLE, "user")[0]
        store.append("remove", [item])
        store.append("install", [item], False)
        events = store.read()
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(events[0].ok)
        self.assertEqual(events[1].app.stamp, item.stamp)
        self.assertEqual(events[1].action, "remove")

    def test_dpkg_logs(self):
        self.file("dpkg.log", "2026-01-02 12:00:00 remove abc:all 1.0 <none>\n2026-01-01 10:00:00 install test:all 1 2\n")
        with gzip.open(self.root/"dpkg.log.2.gz", "wt") as f:
            f.write("2025-12-31 08:00:00 purge xyz:amd64 2.0 <none>\n")
        self.assertEqual([e.app.key for e in stats.dpkg_events(self.root)], ["abc", "xyz:amd64"])

    def test_residues_no_symlinks_and_no_live_packages(self):
        self.file(".config/old/settings", "z"*4096)
        self.file(".config/blender/file", "x"*8192)
        self.file(".cache/link/keep", "keep")
        (self.root/".config/old/link").symlink_to(self.root/".config/blender")
        (self.root/".config/other").symlink_to(self.root/".cache/link")
        events = [stats.Event("2026", "remove", market.App("apt", name, name, "1")) for name in ("old", "blender", "other")]
        items, limited = stats.residues(cat.demo_catalogue(), [], events, self.root)
        self.assertEqual(items, [(self.root/".config/old", 4, False)])
        self.assertFalse(limited)
        self.assertEqual((self.root/".cache/link/keep").read_text(), "keep")
        self.assertTrue(stats.tree_kib(self.root, limit=0)[1])

    def test_evidence_unknown_is_not_rare(self):
        record = self.file("application_state", '<root><application id="org.gimp.GIMP.desktop" last-seen="10000"/></root>')
        xbel = self.file("used.xbel", '<xbel><application name="VLC" modified="1970-02-15T00:00:00Z"/></xbel>')
        now = 46*86400
        evidence = stats.last_seen([record, xbel], now=now)
        apps = [market.App("apt", name, name, "1") for name in ("gimp", "vlc", "unknown")]
        self.assertEqual([k for _, _, k in stats.usage(apps, evidence, 30, now)], ["rare", "recent", "unknown"])
        self.assertNotIn("rare", [k for _, _, k in stats.usage(apps, evidence, 60, now)])

    def test_volumes_known_and_unknown(self):
        total, parts, big = stats.volumes(cat.demo_catalogue(), [market.App("snap", "draw", "Draw", "1")])
        self.assertEqual(total[0], total[1]+total[2])
        self.assertEqual(parts[1], ("snap", None, 1))
        self.assertEqual(big[0].title, "Blender")


class Startup(LocalTest):
    def setUp(self):
        super().setUp()
        self.paths = [self.root/"user", self.root/"system"]
        self.data = "[Desktop Entry]\nType=Application\nName=Draw\nExec=/usr/bin/draw %f\n"

    def test_system_override_is_reversible(self):
        origin = self.file("system/app.desktop", self.data)
        app = startup.entries(self.paths)[0]
        startup.toggle(app, False, self.paths)
        hidden = startup.entries(self.paths)[0]
        self.assertFalse(hidden.enabled)
        self.assertNotIn("Exec=", hidden.path.read_text())
        startup.toggle(hidden, False, self.paths)
        self.assertFalse(hidden.path.exists())
        self.assertEqual(startup.entries(self.paths), [app])
        self.assertEqual(origin.read_text(), self.data)

    def test_local_startup_keeps_command(self):
        path = self.file("user/app.desktop", self.data)
        for state in (False, True):
            startup.toggle(startup.entries(self.paths)[0], False, self.paths)
            self.assertIn("Exec=/usr/bin/draw %f", path.read_text())
            self.assertEqual(startup.entries(self.paths)[0].enabled, state)

    def test_protected_locked_and_stale(self):
        self.file("system/polkit.desktop", self.data)
        with self.assertRaises(ReadError):
            startup.toggle(startup.entries(self.paths)[0], False, self.paths)
        file = self.file("user/test.desktop", self.data.replace("Draw", "Alpha"))
        item = startup.entries(self.paths)[0]
        with self.assertRaises(ReadError):
            startup.toggle(item, True, self.paths)
        file.write_text(self.data)
        with self.assertRaises(ReadError):
            startup.toggle(item, False, self.paths)


class WorkshopTests(LocalTest):
    def wait(self, dialog):
        for _ in range(250):
            if dialog.job is None:
                break
            QTest.qWait(8)
        self.assertIsNone(dialog.job)
        APP.processEvents()

    def window(self, locale):
        settings = QSettings(str(self.root/"prefs.ini"), QSettings.IniFormat)
        settings.setValue("language", locale)
        win = Window(True, settings=settings)
        win.show()
        self.addCleanup(win.close)
        return win

    def test_english_window(self):
        win = self.window("en")
        self.assertEqual(win.nav[1].title, "APT packages")
        self.assertEqual(win.categories.itemText(1), "All packages")
        self.assertEqual(win.nav[6].title, "Clean up")
        self.assertEqual(win.categories.itemText(6), "Dependencies")
        self.assertIn("GiB", win.counter.value)
        self.assertIn("Search", win.search.placeholderText())
        self.assertIn("3D models", win.current().summary)
        self.assertFalse(win.windowIcon().isNull())

    def test_workshop_navigation_and_filter(self):
        win = self.window("fr")
        dialog = Workshop(win)
        dialog.show()
        self.addCleanup(dialog.close)
        with patch.object(tr, "apply") as admin, patch.object(market, "invoke") as invoke:
            for index in range(len(dialog.buttons)):
                if index:
                    dialog.buttons[index].click()
                self.wait(dialog)
                self.assertEqual(index, dialog.page)
                self.assertTrue(dialog.locked)
                if index < 6:
                    self.assertIsNotNone(dialog.table, dialog.title.value)
                    self.assertGreater(dialog.table.topLevelItemCount(), 0)
                if index == 1:
                    find = dialog.host.widget().findChild(QLineEdit)
                    find.setText("movie")
                    self.assertEqual(dialog.table.chosen().title, "Movie Lab")
                    find.setText("zzzz")
                    self.assertIsNone(dialog.table.chosen())
                if index == 4:
                    selector = dialog.host.widget().findChild(QComboBox)
                    selector.setCurrentIndex(2)
                    QTest.qWait(30)
                    self.wait(dialog)
                    self.assertEqual(dialog.days, 90)
                if 5 <= index <= 7:
                    buttons = dialog.host.widget().findChildren(QPushButton)
                    self.assertTrue(buttons)
                    self.assertTrue(all(not button.isEnabled() for button in buttons))
            admin.assert_not_called()
            invoke.assert_not_called()
        dialog.resize(580, 440)
        APP.processEvents()
        self.assertTrue(dialog.combo.isVisible())
        self.assertFalse(dialog.side.isVisible())
        dialog.combo.setCurrentIndex(2)
        self.wait(dialog)
        self.assertEqual(dialog.page, 2)
