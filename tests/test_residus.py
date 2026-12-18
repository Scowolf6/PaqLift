"""Fichiers résiduels."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import Catalogue
from insights import Event, residues
from market import App


class ResidualDirectories(unittest.TestCase):
    def test_only_successfully_removed_and_still_absent_apps_are_candidates(self):
        gone = App("snap", "ancien", "Ancien", "1")
        failed = App("snap", "present", "Présent", "1")
        back = App("apt", "dessin", "Dessin", "1")
        events = [Event("", "remove", gone), Event("", "remove", failed, False),
                  Event("", "purge", back)]
        installed = [App("snap", "dessin", "Dessin", "2")]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for app in (gone, failed, back):
                (root / ".config" / app.key).mkdir(parents=True)
            results, limited = residues(Catalogue({}), installed, events, home=root)
            self.assertFalse(limited)
            self.assertEqual([row[0] for row in results], [root / ".config" / "ancien"])
            self.assertTrue(all((root / ".config" / app.key).is_dir() for app in (gone, failed, back)))

    def test_automatic_directory_names_are_never_suggested_for_cleanup(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".config" / "autostart").mkdir(parents=True)
            event = Event("", "remove", App("apt", "autostart", "Autostart", "1"))
            results, _ = residues(Catalogue({}), [], [event], home=root)
        self.assertFalse(results)
