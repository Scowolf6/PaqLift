"""Inventaire multi-source sans connexion, shell ni intervention sur le profil."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
import catalogue as cat
import market
import projects
import sources


class Sources(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        self.data = cat.Catalogue({})

    def attach(self, apps=()):
        sources.attach(self.data, self.home, self.home/"sys", lambda _: (apps, []))

    def create(self, name, contents):
        f = self.home/name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(contents)
        return f

    def test_image_launcher_not_executed_or_counted_twice(self):
        path = self.create("Applications/One Test.AppImage", b"\x7fELF1234AI\x02rest")
        self.create("Downloads/False.AppImage", b"text")
        path.with_name("Bad.AppImage").symlink_to(path)
        self.create(".local/share/applications/suite.desktop",
                    f'[Desktop Entry]\nType=Application\nName=Sample\nExec="{path}" %u\n'.encode())
        with patch("subprocess.run") as execute:
            self.attach()
            execute.assert_not_called()
        row, = self.data.filter(0)
        self.assertEqual((row.name,row.channel),("Sample","appimage"))
        path.write_text("replaced")
        with self.assertRaises(cat.ReadError):
            projects.trash(row.local.payload, lambda *_:self.fail())

    def test_user_project_and_developer_tools(self):
        self.create(".local/share/applications/cyberbot.desktop",
                    b"[Desktop Entry]\nType=Application\nName=CyberBot\nExec=cyberbot\n")
        self.create(".local/lib/python3.11/site-packages/mon_test.dist-info/METADATA", b"Name: abcXyz\nVersion: 1\n")
        self.create(".local/lib/node_modules/@org/test/package.json", b'{"name":"@org/test","version":"1.0"}')
        exe = self.create(".local/bin/render_report", b"#!/bin/sh\nexit 1")
        exe.chmod(0o700)
        self.attach()
        self.assertEqual([p.name for p in self.data.filter(0)],["CyberBot"])
        for query,kind in (("@org/test","npm"),("abcxyz","python"),("render_report","tool")):
            self.assertEqual([p.channel for p in self.data.filter(1,query)],[kind])
            self.assertEqual(len(self.data.filter(0,source=kind)),1)
        self.assertFalse(self.data.entries)

    def test_compare_scopes_and_protected_components(self):
        app = "org.demo.Video/x86_64/stable"
        self.attach([market.App("flatpak",app,"Vidéo","2",s,"flathub") for s in market.SCOPES]+
                    [market.App("snap","core24","core24","24",protected=True)])
        rows = self.data.filter(0, source="duplicates")
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0].key,rows[1].key)
        self.assertFalse(self.data.filter(0,"core24"))
        self.assertTrue(self.data.filter(1,"core24")[0].safeguard)
        self.attach()
        self.assertFalse(self.data.duplicates or self.data.search)

    def test_demo_never_probes_system(self):
        demo = cat.demo_catalogue()
        with patch("sources.children",side_effect=AssertionError), patch("market.invoke",side_effect=AssertionError):
            sources.attach(demo)
        self.assertEqual(demo.filter(1,"Movie Lab")[0].channel,"flatpak")
        self.assertNotIn("draw-studio",demo.entries)
