"""Les dates ne sont pas dérivées de la dernière mise à niveau."""
import gzip
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import Catalogue, Package
from chronology import date_text, index_packages


class InstallationOrder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        items = [Package("photo", "2", 900, "graphics", "", "all"),
                 Package("son:amd64", "1", 12, "audio", ""),
                 Package("son:i386", "1", None, "audio", "", "i386")]
        self.data = Catalogue({p.key: p for p in items})

    def test_rotation_architecture_and_upgrades(self):
        with gzip.open(self.root/"dpkg.log.6.gz", "wt") as log:
            log.write("2025-02-10 15:22:00 install photo:all <none> 1\n"
                      "2025-02-11 09:10:00 install son:amd64 <none> 1\n")
        (self.root/"dpkg.log").write_text(
            "2025-02-13 12:10:02 upgrade photo:all 1 2\n"
            "2025-02-14 11:12:00 status installed photo:all 2\n")
        index_packages(self.data, self.root)
        self.assertEqual([p.key for p in self.data.filter(1, sort=3)], ["son:amd64", "photo", "son:i386"])
        self.assertEqual([p.key for p in self.data.filter(1, sort=4)], ["photo", "son:amd64", "son:i386"])
        self.assertEqual(self.data.entries["photo"].installed, datetime(2025, 2, 10, 15, 22))
        self.assertIsNone(self.data.entries["son:i386"].installed)

    def test_removed_reinstalled_same_day_and_missing_data(self):
        (self.root/"dpkg.log.1").write_text("2024-02-01 01:00:00 install son:i386 <none> 1\n")
        (self.root/"dpkg.log").write_text(
            "2025-02-12 08:00:00 install photo:all <none> 1\n"
            "2025-02-12 09:00:00 remove photo:all 1 <none>\n"
            "2025-02-12 12:10:00 install son:amd64 <none> 1\n"
            "2025-02-12 12:10:01 install photo:all <none> 2\n"
            "2025-02-12 13:00:00 remove son:i386 1 <none>\n"
            "2099-02-12 14:00:00 install son:i386 <none> 1\n")
        index_packages(self.data, self.root, now=datetime(2026, 1, 1))
        self.assertEqual(self.data.filter(1, sort=3)[0].key, "photo")
        self.assertIsNone(self.data.entries["son:i386"].installed)

    def test_bounded_corrupt_and_linked_logs(self):
        (self.root/"hidden").write_text("2025-02-01 10:00:00 install photo:all <none> 1\n")
        (self.root/"dpkg.log").symlink_to(self.root/"hidden")
        (self.root/"dpkg.log.1.gz").write_bytes(b"broken")
        index_packages(self.data, self.root)
        self.assertTrue(all(p.installed is None for p in self.data.entries.values()))
        (self.root/"dpkg.log.1").write_bytes((self.root/"hidden").read_bytes()*2)
        index_packages(self.data, self.root, budget=60)
        self.assertIsNone(self.data.entries["photo"].installed)

    def test_sort_by_size_and_estimated_label(self):
        self.assertEqual([p.kib for p in self.data.filter(1, sort=5)], [12, 900, None])
        self.assertEqual([p.kib for p in self.data.filter(1, sort=1)], [900, 12, None])
        self.assertEqual(self.data.filter(1, sort=6)[-1].key, "photo")
        row = self.data.entries["photo"]
        row.installed = datetime(2025, 2, 12)
        row.estimated = True
        self.assertTrue(date_text(row).startswith("≈"))
