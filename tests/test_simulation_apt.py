"""Simulation et purge APT."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import Catalogue, ReadError, demo_catalogue, simulate
from transaction import token


class RemovalPreview(unittest.TestCase):
    def test_selected_dependency_is_counted_once(self):
        plan = simulate(demo_catalogue(), ["blender", "atelier-rendu", "blender"])
        self.assertEqual(plan.requested, ["blender", "atelier-rendu"])
        self.assertEqual(plan.extra, ["atelier-modeles"])
        self.assertEqual(plan.total, 411 * 1024)

    def test_residual_purge_cannot_remove_an_installed_app(self):
        data = Catalogue(demo_catalogue().entries)
        output = "Purg outil-exemple\nPurg blender [4.2.1]\n"
        plan = simulate(data, ["outil-exemple"], purge=True, reader=lambda _: (output, ""))
        self.assertEqual(plan.extra, ["blender"])
        self.assertTrue(plan.caution)
        with self.assertRaises(ReadError):
            token(data, plan, "purge")
