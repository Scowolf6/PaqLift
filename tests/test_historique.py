"""Historique local."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from insights import History
from market import App


class HistoryRetention(unittest.TestCase):
    def test_failed_removal_preserves_flatpak_identity_after_reopening(self):
        app = App("flatpak", "org.demo.Photo/x86_64/stable", "Photo", "2", "user", "flathub")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "journal privé.sqlite3"
            History(path).append("remove", [app], ok=False)
            event, = History(path).read()
        self.assertFalse(event.ok)
        self.assertEqual(event.action, "remove")
        self.assertEqual(event.app.stamp, app.stamp)

    def test_retention_keeps_newest_entries_even_with_an_identical_timestamp(self):
        apps = [App("apt", f"outil-{n}", "Outil", "1") for n in range(2001)]
        with TemporaryDirectory() as folder:
            history = History(Path(folder) / "journal.sqlite3")
            history.append("remove", apps)
            events = history.read()
        self.assertEqual(len(events), 2000)
        self.assertEqual(events[0].app.key, "outil-2000")
        self.assertEqual(events[-1].app.key, "outil-1")
