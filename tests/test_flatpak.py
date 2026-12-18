"""Applications Flatpak."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import ReadError
from market import flat_command, parse_flatpak


class FlatpakScope(unittest.TestCase):
    def setUp(self):
        record = "org.demo.Draw\tx86_64\tstable\tDessin\t1.2\tflathub\t2.5 MiB\n"
        self.stable, self.beta = parse_flatpak(record + record.replace("stable", "beta"), "user")

    def test_removal_is_scoped_to_the_selected_branch(self):
        args = flat_command(self.stable, installed=[self.beta, self.stable])
        self.assertEqual(args[-1], "app/org.demo.Draw/x86_64/stable")
        self.assertIn("--user", args)
        self.assertIn("--no-related", args)
        self.assertNotIn("--delete-data", args)

    def test_other_source_or_system_copy_does_not_match_preview(self):
        for current in (replace(self.stable, origin="test-repo"),
                        replace(self.stable, scope="system")):
            with self.subTest(current=current), self.assertRaises(ReadError):
                flat_command(self.stable, installed=[self.beta, current])
