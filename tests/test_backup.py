"""Une sauvegarde décrit une liste et ne peut pas imposer une commande."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import backup
import catalogue
import sources


class Backups(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"logiciels.json"
        self.data = catalogue.demo_catalogue()
        sources.attach(self.data)

    def test_private_roundtrip_and_diff(self):
        with patch("subprocess.run") as command:
            n = backup.save(self.path,self.data)
            self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
            apps = backup.load(self.path)
            self.assertEqual(len(apps),n)
            self.assertNotIn("core24", self.path.read_text())
            self.assertNotIn("/Applications", self.path.read_text())
            self.assertEqual({s for s,_ in backup.compare(apps,self.data)},{"present"})
            diff = backup.compare(apps,catalogue.Catalogue({}))
            self.assertEqual({a.kind for s,a in diff if s=="missing"},{"apt","snap","flatpak"})
            self.assertEqual({a.kind for s,a in diff if s=="manual"},{"appimage"})
            command.assert_not_called()

    def test_invalid_entries_and_links(self):
        valid = dict(kind="apt",key="blender",scope="",origin="")
        for bad in (dict(key="apt"),dict(key="foo-"),dict(key="./a.deb"),dict(key="x=2"),
                    dict(key="--config"),dict(key="foo;true"),dict(key="uninstallpro"),
                    dict(kind="snap",key="core24",scope="system"),dict(cmd="/bin/sh"),
                    dict(kind="flatpak",key="org.demo.A/x86_64/stable",scope="user",origin="-d")):
            with self.assertRaises(catalogue.ReadError):
                backup.parse({**valid,**bad})
        self.path.write_text(json.dumps(dict(format=backup.FORMAT,items=[valid,valid])))
        with self.assertRaises(catalogue.ReadError):
            backup.load(self.path)
        link = self.path.parent/"link.json"
        link.symlink_to(self.path)
        with self.assertRaises(OSError):
            backup.load(link)
        with self.assertRaises(catalogue.ReadError):
            backup.save(link,self.data)
        self.path.write_bytes(b"0"*(backup.LIMIT+1))
        with self.assertRaises(catalogue.ReadError):
            backup.load(self.path)

    def test_scope_and_origin(self):
        app = backup.parse(dict(kind="flatpak",key="org.demo.Movie/x86_64/stable",scope="system",origin="alt"))
        self.assertEqual(backup.compare([app],self.data)[0][0],"origin")
