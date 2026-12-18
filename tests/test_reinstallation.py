"""Réinstallation APT."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import ReadError
from market import apt_install_plan


class ReinstallPlan(unittest.TestCase):
    def test_dependency_change_alters_confirmation_for_same_target(self):
        report = "Inst libdessin (1 dépôt)\nInst dessin:i386 (2 dépôt)\n"
        first, _, command = apt_install_plan("dessin:i386", lambda _: report)
        second, _, _ = apt_install_plan("dessin:i386", lambda _: report.replace("(1 ", "(3 "))
        self.assertNotEqual(first, second)
        self.assertEqual(command[-2:], ["--", "dessin:i386"])
        self.assertIn("--no-remove", command)
        self.assertIn("--no-upgrade", command)

    def test_another_architecture_cannot_replace_the_requested_one(self):
        with self.assertRaises(ReadError):
            apt_install_plan("dessin:i386", lambda _: "Inst dessin:amd64 (2 dépôt)\n")
