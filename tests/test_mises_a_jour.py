"""Mises à jour de PaqLift."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import ReadError
from updates import action, check


class UpdateConfirmation(unittest.TestCase):
    plan = ("Inst uninstallpro [6.0.0~rc1] (6.0.0 PaqLift [all])\n"
            "Conf uninstallpro (6.0.0 PaqLift [all])\n")

    def test_debian_release_candidate_can_advance_to_final(self):
        old, new, stamp = check(lambda _: self.plan)
        self.assertEqual((old, new), ("6.0.0~rc1", "6.0.0"))
        command = action("update", stamp, [], lambda _: self.plan)
        self.assertEqual(command[-1], "uninstallpro=6.0.0")
        self.assertIn("--only-upgrade", command)
        self.assertIn("--no-remove", command)

    def test_changed_starting_version_or_withdrawn_offer_cancels_action(self):
        _, _, stamp = check(lambda _: self.plan)
        for current in ("", self.plan.replace("rc1", "rc2")):
            with self.subTest(current=current), self.assertRaises(ReadError):
                action("update", stamp, [], lambda _: current)
