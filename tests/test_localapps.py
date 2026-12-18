"""Applications du compte et reçus locaux, dans un faux répertoire XDG."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import Catalogue, ReadError
from chronology import date_text
import localapps
import projects
import receipts


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LocalApps(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "Données locales"
        self.menu = self.root / "applications"
        self.menu.mkdir(parents=True)
        self.desktop = self.menu / "cyberbot-0.14.0.desktop"
        self.desktop.write_text("[Desktop Entry]\nType=Application\nName=CyberBot\nExec=/bin/false\n")
        self.folder = self.root / "cyberbot" / "0.14.0"
        self.receipt = self.folder / receipts.RECEIPT
        self.manifest = {"version": "0.14.0", "entry": digest(self.desktop), "files": {}}
        for key in ("app/agent.py", "app/web/mark.svg", "Lancer_CyberBot.sh", "Desinstaller_CyberBot.sh"):
            path = self.folder / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("exemple")
            self.manifest["files"][key] = digest(path)
        self.receipt.write_text(json.dumps(self.manifest))

    def installation(self):
        single, = receipts.discover(self.root)
        return single

    def test_xdg_search_and_date_are_independent_of_apt(self):
        data = Catalogue({})
        with patch.dict(os.environ, HOME=str(self.home), XDG_DATA_HOME=str(self.root)):
            localapps.attach(data)
            items = projects.inventory(data, system=self.home/"system")
        self.assertEqual(len([p for p in items if p.application]), 1)
        app, = data.filter(0, "CYBERBOT")
        self.assertEqual(app.version, "0.14.0")
        self.assertEqual(app.local.folder, self.folder)
        self.assertTrue(app.icon.endswith("app/web/mark.svg"))
        self.assertTrue(date_text(app).startswith("≈"))
        self.assertEqual(data.filter(1, "cyberbot 0.14.0"), [app])
        self.assertFalse(data.entries)
        self.assertFalse(data.filter(1))
        self.assertFalse(data.filter(3, "cyberbot"))

    def test_generic_personal_launcher_is_read_only_and_refreshable(self):
        self.receipt.unlink()
        data = Catalogue({})
        localapps.attach(data, self.root)
        app, = data.filter(0)
        self.assertIsNone(app.local.installation)
        self.desktop.unlink()
        localapps.attach(data, self.root)
        self.assertEqual(data.filter(0), [])

    def test_ignores_hidden_broken_or_linked_desktop_files(self):
        for name, content in (("bad", "[Desktop Entry"), ("hidden", "Hidden=true"),
                              ("background", "NoDisplay=true")):
            (self.menu / (name+".desktop")).write_text(self.desktop.read_text()+content)
        (self.menu / "alias.desktop").symlink_to(self.desktop)
        os.mkfifo(self.menu / "pipe.desktop")
        self.assertEqual(len(list(localapps.applications(self.root))), 1)

    def test_missing_launcher_does_not_hide_a_valid_installation(self):
        self.desktop.unlink()
        app, = localapps.applications(self.root)
        self.assertEqual(app.name, "CyberBot")
        self.assertFalse(receipts.preview(app.local.installation).launcher)

    def test_traversal_or_wrong_version_never_grants_removal(self):
        for bad in ["../private", "app/../private", "/etc/test", "app//a", "a\nb", receipts.RECEIPT]:
            with self.subTest(key=bad):
                files = dict(self.manifest["files"], **{bad: digest(self.desktop)})
                self.receipt.write_text(json.dumps(dict(self.manifest, files=files)))
                app, = localapps.applications(self.root)
                self.assertIsNone(app.local.installation)
        self.receipt.write_text(json.dumps(dict(self.manifest, version="0.12.0")))
        self.assertFalse(list(receipts.discover(self.root)))

    def test_link_in_folder_is_refused(self):
        app = self.installation()
        (self.folder / "app").rename(self.home / "external")
        (self.folder / "app").symlink_to(self.home / "external")
        with self.assertRaises((ReadError, OSError)):
            receipts.preview(app)
        self.assertTrue((self.home / "external/agent.py").exists())

    @patch("receipts.os.geteuid", return_value=1000)
    def test_removal_scoped_to_one_version(self, _uid):
        sibling = self.folder.parent / "0.13.0"
        sibling.mkdir()
        self.assertTrue(receipts.remove(receipts.preview(self.installation())))
        self.assertFalse(self.desktop.exists())
        self.assertFalse(self.folder.exists())
        self.assertTrue(sibling.is_dir())

    @patch("receipts.os.geteuid", return_value=1000)
    def test_profile_modified_files_and_added_data_are_preserved(self, _uid):
        profile = self.root / "CyberBot-Vigilance"
        profile.mkdir()
        modified = self.folder / "app/agent.py"
        personal = self.folder / "app/notes"
        for path in (profile/"data", modified, self.desktop, personal):
            path.write_text("conserver")
        plan = receipts.preview(self.installation())
        self.assertFalse(plan.launcher)
        self.assertIn("app/agent.py", plan.kept)
        self.assertFalse(receipts.remove(plan))
        self.assertFalse((self.folder / "Lancer_CyberBot.sh").exists())
        for path in (profile/"data", modified, self.desktop, personal):
            self.assertEqual(path.read_text(), "conserver")

    @patch("receipts.os.geteuid", return_value=1000)
    def test_change_after_preview_cancels_before_any_deletion(self, _uid):
        plan = receipts.preview(self.installation())
        for path in (self.desktop, self.folder / "app/web/mark.svg", self.receipt):
            old = path.read_bytes()
            path.write_bytes(old+b" ")
            with self.assertRaises(ReadError):
                receipts.remove(plan)
            path.write_bytes(old)
            self.assertTrue((self.folder / "Desinstaller_CyberBot.sh").exists())

    def test_never_remove_as_root(self):
        plan = receipts.preview(self.installation())
        with patch("receipts.os.geteuid", return_value=0), self.assertRaises(ReadError):
            receipts.remove(plan)
        self.assertTrue(self.receipt.exists())
