"""Cache APT."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from catalogue import APT, ReadError
from transaction import cache_state, checked_command


class CachePreview(unittest.TestCase):
    def test_renamed_archive_invalidates_preview_even_at_same_size(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "a.deb"
            archive.write_bytes(b"a" * 1024)
            before = cache_state(root)
            archive.rename(root / "b.deb")
            after = cache_state(root)
        self.assertEqual((after.count, after.kib), (before.count, before.kib))
        with patch("transaction.cache_state", return_value=after):
            with self.assertRaises(ReadError):
                checked_command("clean", before.signature, [])
            command, _ = checked_command("clean", after.signature, [])
            self.assertEqual(command, [APT, "clean"])

    def test_partial_download_alone_cannot_authorize_clean(self):
        with TemporaryDirectory() as folder:
            partial = Path(folder) / "partial"
            partial.mkdir()
            (partial / "pending.deb").write_bytes(b"partial")
            state = cache_state(Path(folder))
        self.assertEqual(state.count, 0)
        with patch("transaction.cache_state", return_value=state):
            with self.assertRaises(ReadError):
                checked_command("clean", state.signature, [])
