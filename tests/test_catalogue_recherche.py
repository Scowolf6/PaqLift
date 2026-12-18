"""Catalogue et recherche."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import Catalogue, Package


class CatalogueFilters(unittest.TestCase):
    def setUp(self):
        rows = [
            Package("image:amd64", "1", 51200, "graphics", "Retouche photo",
                    app="Éditeur", manual=True),
            Package("image:i386", "1", 51199, "graphics", "Retouche photo",
                    arch="i386", app="Éditeur", manual=None),
            Package("ancien", "1", 70000, "graphics", "Retouche photo",
                    residual=True, manual=True),
        ]
        self.data = Catalogue({row.key: row for row in rows})

    def test_large_filter_includes_exactly_fifty_mib_and_only_installed(self):
        self.assertEqual([p.key for p in self.data.filter(2)], ["image:amd64"])
        self.assertEqual([p.key for p in self.data.filter(7)], ["ancien"])

    def test_tokens_combine_across_title_summary_and_architecture(self):
        rows = self.data.filter(0, "photo  EDITEUR i386")
        self.assertEqual([p.key for p in rows], ["image:i386"])
        self.assertEqual(self.data.filter(3, "i386"), [])
        self.assertEqual([p.key for p in self.data.filter(3)], ["image:amd64"])
