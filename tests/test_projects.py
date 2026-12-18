"""Simuler install.sh et make install dans une racine temporaire."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import projects
import releases
from catalogue import Catalogue, Package, ReadError


class Projects(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home"
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        self.data = Catalogue({})

    def scan(self, extra=()):
        return projects.inventory(self.data, self.home, extra, self.root)

    def test_local_and_system_installations(self):
        for folder in (self.root/"usr/local/bin", self.bin):
            folder.mkdir(parents=True, exist_ok=True)
            exe = folder/"mon-outil"
            exe.write_text("#!/bin/sh\nexit 0\n")
            exe.chmod(0o755)
        (self.root/"opt/Projet").mkdir(parents=True)
        rows = self.scan()
        self.assertEqual({p.kind for p in rows}, {"Local", "System", "Projet"})
        system = next(p for p in rows if p.kind == "System")
        with self.assertRaises(ReadError):
            projects.trash(system, Mock())

    def test_replaced_file_is_preserved(self):
        exe = self.bin/"outil"
        exe.write_text("a")
        exe.chmod(0o755)
        item, = self.scan()
        exe.write_text("autre")
        with patch.object(Path, "home", return_value=self.home), self.assertRaises(ReadError):
            projects.trash(item, Mock())

    def test_link_itself_is_targeted(self):
        link = self.bin/"raccourci"
        link.symlink_to(self.root/"fichier")
        item, = self.scan()
        run = Mock()
        with patch.object(Path, "home", return_value=self.home):
            projects.trash(item, run)
        self.assertEqual(run.call_args[0][0], ["/usr/bin/gio", "trash", "--", str(link)])

    def test_source_tree_only_inspected(self):
        source = self.home/"Mon projet"
        (source/"build").mkdir(parents=True)
        (source/"Makefile").write_text("uninstall:\n\texit 1\n")
        (source/"uninstall.sh").write_text("exit 1")
        (source/"build/install_manifest.txt").write_text("/usr/local/bin/mon-projet\n")
        with patch("subprocess.run") as run:
            item, = self.scan([source])
            self.assertEqual(item.target, str(source))
            clues = projects.instructions(source)
            self.assertEqual(len(clues), 3)
            self.assertIn("make -C", clues[1])
            run.assert_not_called()

    def test_appimage_magic_and_symlinks(self):
        apps = self.home/"Applications"
        apps.mkdir()
        (apps/"bad.AppImage").write_bytes(b"invalid")
        (apps/"ok.AppImage").write_bytes(b"\x7fELF1234AI\x02")
        (apps/"alias.AppImage").symlink_to(apps/"ok.AppImage")
        item, = self.scan()
        self.assertEqual(item.title, "ok")

    def test_package_without_launcher(self):
        pkg = Package("uninstallpro", "6.0.0", 200, "admin", "", "all", manual=True)
        self.data = Catalogue({pkg.key: pkg})
        path = Path(__file__).resolve().parents[1]/"distributions/6.0.0/PaqLift_6.0.0_all.deb"
        self.assertEqual(projects.identify(path, self.data), pkg.key)
        self.assertEqual(self.scan()[0].target, pkg.key)
        with self.assertRaises(ReadError):
            projects.identify(path, Catalogue({}))


class Updates(unittest.TestCase):
    def test_only_newer_versions(self):
        read = lambda *_: json.dumps({"version": "6.10.0", "sha256": "a"*64})
        self.assertTrue(releases.check("6.9.0", read))
        self.assertIsNone(releases.check("6.10.0", read))
        self.assertIsNone(releases.check("7.0.0", read))

    def test_wrong_hash_and_unsafe_version(self):
        with self.assertRaises(ValueError):
            releases.download(("6.1.0", "a"*64), lambda *_: b"!<arch>\n")
        with self.assertRaises(ValueError):
            releases.check("6.1.0", lambda *_: json.dumps({"version":"../bad", "sha256":"a"*64}))

    def test_verified_download(self):
        binary = b"!<arch>\ntest"
        with tempfile.TemporaryDirectory() as tmp, patch("tempfile.mkdtemp", return_value=tmp):
            path = releases.download(("6.2.0", hashlib.sha256(binary).hexdigest()), lambda *_: binary)
            self.assertEqual(path.read_bytes(), binary)


class UserUninstaller(unittest.TestCase):
    def test_real_make_and_script_in_temporary_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, text in (("Makefile", "uninstall:\n\trm -f fixture\n"),
                               ("uninstall.sh", "rm -f fixture\n")):
                (root/"fixture").touch()
                path = root/name
                path.write_text(text)
                plan = projects.prepare_uninstall(path)
                if projects.os.geteuid() == 0:
                    with self.assertRaises(ReadError):
                        projects.uninstall(plan)
                else:
                    projects.uninstall(plan)
                    self.assertFalse((root/"fixture").exists())

    def test_refuse_modified_file_or_missing_target(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"Makefile"
            path.write_text("uninstall:\n\ttrue\n")
            plan = projects.prepare_uninstall(path)
            path.write_text("uninstall:\n\tfalse\n")
            runner = Mock()
            with self.assertRaises(ReadError):
                projects.uninstall(plan, runner)
            runner.assert_not_called()
            path.write_text("install:\n\ttrue\n")
            with self.assertRaises(ReadError):
                projects.prepare_uninstall(path)
