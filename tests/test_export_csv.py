"""Export CSV."""
import csv
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import Package
from dialogs import write_csv


class SpreadsheetExport(unittest.TestCase):
    def export(self, summary):
        package = Package("dessin", "1.2", None, "graphics", summary, app="Éditeur")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "inventaire.csv"
            write_csv(path, [package])
            with path.open(encoding="utf-8-sig", newline="") as stream:
                header, row = csv.reader(stream, delimiter=";")
        self.assertEqual(len(header), len(row))
        self.assertEqual(header[-2], "Source")
        return row

    def test_quotes_separators_newlines_and_missing_size_survive_export(self):
        summary = 'Photo; vidéo "HD"\nDeuxième ligne'
        row = self.export(summary)
        self.assertEqual(row[0], "Éditeur")
        self.assertEqual(row[4], "")
        self.assertEqual(row[-1], summary)

    def test_formula_prefix_after_whitespace_remains_plain_text(self):
        for sign in "=+-@":
            value = " \t" + sign + "1"
            with self.subTest(sign=sign):
                self.assertEqual(self.export(value)[-1], "'" + value)
