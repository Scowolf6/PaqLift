"""Démarrage de session."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import ReadError
from startup import entries, toggle


class StartupPriority(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.paths = [Path(folder.name) / name for name in ("user", "system")]
        for root in self.paths:
            root.mkdir()
        self.local, self.system = [root / "dessin.desktop" for root in self.paths]
        self.content = "[Desktop Entry]\nType=Application\nName=Dessin\nExec=/usr/bin/dessin\n"
        self.system.write_text(self.content)

    def test_disabled_user_override_masks_system_entry(self):
        self.local.write_text(self.content + "Hidden=true\n")
        entry, = entries(self.paths)
        self.assertEqual(entry.path, self.local)
        self.assertFalse(entry.enabled)

    def test_override_created_after_preview_is_not_replaced(self):
        original, = entries(self.paths)
        change = self.content + "X-GNOME-Autostart-enabled=false\n"
        self.local.write_text(change)
        with self.assertRaises(ReadError):
            toggle(original, False, self.paths)
        self.assertEqual(self.local.read_text(), change)
        self.assertEqual(self.system.read_text(), self.content)
