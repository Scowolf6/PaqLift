"""Occupation du disque."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import Catalogue, Package
from insights import volumes
from market import App


class DiskBreakdown(unittest.TestCase):
    def test_totals_cover_all_packages_while_ranking_is_limited(self):
        packages = [Package(f"outil-{n}", "1", n, "utils", "") for n in range(1, 27)]
        packages.append(Package("reste", "1", 500, "utils", "", residual=True))
        data = Catalogue({p.key: p for p in packages}, demo=True)
        snap = App("snap", "dessin", "Dessin", "1", kib=80)
        _, totals, largest = volumes(data, [snap])
        self.assertIn(("apt", sum(range(1, 27)), 0), totals)
        self.assertEqual([p.kib for p in largest], [80] + list(range(26, 2, -1)))

    def test_unknown_is_distinct_from_a_measured_zero(self):
        apps = [App("snap", "a", "A", "1", kib=0), App("snap", "b", "B", "1"),
                App("flatpak", "org.demo.C/x86_64/stable", "C", "1")]
        _, totals, largest = volumes(Catalogue({}, demo=True), apps)
        self.assertIn(("snap", 0, 1), totals)
        self.assertIn(("flatpak", None, 1), totals)
        self.assertFalse(largest)
