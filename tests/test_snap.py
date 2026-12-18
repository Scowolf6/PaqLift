"""Applications Snap."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import ReadError
from market import App, SNAP, snap_command


class SnapConfirmation(unittest.TestCase):
    def setUp(self):
        self.draw = App("snap", "draw", "Draw", "1.2 · 12", "system", "latest/stable")

    def test_only_the_selected_instance_is_targeted(self):
        second = replace(self.draw, key="draw_beta")
        args = snap_command("snap-remove", second.stamp, [second.key], [self.draw, second])
        self.assertEqual(args, [SNAP, "remove", "draw_beta"])

    def test_same_public_version_does_not_authorize_a_new_revision_or_channel(self):
        for current in (replace(self.draw, version="1.2 · 13"),
                        replace(self.draw, origin="latest/beta")):
            with self.subTest(current=current), self.assertRaises(ReadError):
                snap_command("snap-remove", self.draw.stamp, ["draw"], [current])
