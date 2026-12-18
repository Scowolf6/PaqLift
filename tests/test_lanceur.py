"""Icône et lanceur de bureau."""
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from desktop import install


class DesktopShortcut(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        repo = Path(__file__).resolve().parents[1]
        self.source = repo / "packaging" / "paqlift.desktop"
        self.icon = repo / "assets" / "paqlift-256.png"
        self.target, _ = install(self.folder, self.source, self.icon, trust=False)

    def test_automatic_refresh_does_not_overwrite_an_unchanged_shortcut(self):
        original = self.target.stat().st_ino
        with patch("desktop.subprocess.run") as runner:
            target, _ = install(self.folder, self.source, self.icon, automatic=True)
            runner.assert_not_called()
        self.assertEqual(target.stat().st_ino, original)
        self.assertIn(f"Icon={self.icon}", target.read_text(encoding="utf-8").splitlines())

    def test_explicit_repair_restores_execute_bit(self):
        self.target.chmod(0o644)
        target, _ = install(self.folder, self.source, self.icon, trust=False)
        self.assertTrue(os.access(target, os.X_OK))
        self.assertEqual(target, self.target)
